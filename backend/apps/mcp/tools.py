"""Claude-д өгөх үйлдлүүд (tools).

Tool бүр одоо байгаа админы API-ийн нэг endpoint-ийг дотроос нь дуудна. Тиймээс эрх, шалгалт, бизнес дүрэм нь админ
хуудастай яг ижил бөгөөд энд давтагдахгүй.
"""

from dataclasses import dataclass, field
from functools import cache
from io import BytesIO
from string import Formatter

from django.conf import settings
from django.core.handlers.wsgi import WSGIRequest
from django.urls import resolve
from django.utils.http import urlencode
from rest_framework import serializers as drf
from rest_framework.renderers import JSONRenderer

from apps.contest.models import MaterialsStatus, PaymentStatus
from apps.contest.optcg import SETTINGS_FIELDS
from apps.payments.models import ExpenseCategory, IncomeCategory, Payment, TxnStatus
from apps.payments.services import EXCLUDED_INCOME
from apps.staff import serializers as s
from apps.tickets.models import OrderStatus

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


class InvalidArguments(Exception):
    """Claude tool-ийг буруу утгаар дуудсан."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    method: str
    path: str  # /<prefix>api/-аас хойших зам; {id} г.м.-ийг arguments-аас орлуулна
    properties: dict = field(default_factory=dict)
    required: tuple = ()
    # Буцаахад хэцүү, эсвэл хүнд имэйл/SMS илгээдэг: Claude хэрэглэгчээс заавал лавлах ёстой.
    destructive: bool = False

    @property
    def read_only(self) -> bool:
        return self.method == "GET"

    @property
    def path_params(self) -> tuple[str, ...]:
        return tuple(name for _, name, _, _ in Formatter().parse(self.path) if name)

    def definition(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": {
                "type": "object",
                "properties": {**{p: INTEGER for p in self.path_params}, **self.properties},
                "required": [*self.path_params, *self.required],
                "additionalProperties": False,
            },
            "annotations": {
                "readOnlyHint": self.read_only, "destructiveHint": self.destructive, "openWorldHint": False,
            },
        }


@dataclass(frozen=True)
class ToolResult:
    text: str
    status_code: int

    @property
    def is_error(self) -> bool:
        return self.status_code >= 400


# ---------- JSON schema ----------

INTEGER = {"type": "integer"}
STRING = {"type": "string"}
BOOLEAN = {"type": "boolean"}
PAGE = {
    "page": {"type": "integer", "minimum": 1},
    "page_size": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE_SIZE},
}


def _text(description: str) -> dict:
    return {"type": "string", "description": description}


def _enum(choices, description: str = "") -> dict:
    labels = ", ".join(f"{value} = {label}" for value, label in choices)
    return {"type": "string", "enum": [value for value, _ in choices],
            "description": f"{description} {labels}".strip()}


_FIELD_TYPES = (
    (drf.BooleanField, {"type": "boolean"}),
    (drf.IntegerField, {"type": "integer"}),
    (drf.DateTimeField, {"type": "string", "format": "date-time"}),
    (drf.DateField, {"type": "string", "format": "date"}),
    (drf.TimeField, {"type": "string", "description": "HH:MM"}),
    (drf.JSONField, {}),
)

_JSON_FIELD_HELP = {
    "rules": "Удирдамжийн object. Зөвхөн өөрчлөх түлхүүрээ илгээнэ; бүтцийг одоогийн утгаас нь харна.",
    "rules_en": "rules-ийн англи хувилбар, ижил бүтэцтэй.",
    "material_slots": "Файлын хэсгүүдийн БҮРЭН жагсаалт (key, label, label_en, types, max_mb) — илгээгээгүй хэсэг хасагдана.",
}


def _field_schema(name: str, f: drf.Field) -> dict:
    schema = dict(next((schema for cls, schema in _FIELD_TYPES if isinstance(f, cls)), STRING))
    if isinstance(f, drf.ChoiceField):
        schema = _enum(list(f.choices.items()))
    if f.allow_null and "type" in schema:
        schema["type"] = [schema["type"], "null"]
        if "enum" in schema:
            schema["enum"] = [*schema["enum"], None]
    notes = [str(f.label or ""), schema.get("description", ""), str(f.help_text or ""), _JSON_FIELD_HELP.get(name, "")]
    schema["description"] = ". ".join(n for n in notes if n)
    return schema


def _writable(serializer_class, only=None) -> dict:
    return {
        name: f for name, f in serializer_class().fields.items()
        if not f.read_only and (only is None or name in only)
    }


def _create(name, description, path, serializer_class) -> Tool:
    fields = _writable(serializer_class)
    return Tool(name, description, "POST", path, {n: _field_schema(n, f) for n, f in fields.items()},
                tuple(n for n, f in fields.items() if f.required))


def _update(name, description, path, serializer_class, only=None) -> Tool:
    fields = _writable(serializer_class, only)
    return Tool(name, f"{description} Зөвхөн өөрчлөх талбараа илгээнэ.", "PATCH", path,
                {n: _field_schema(n, f) for n, f in fields.items()})


# ---------- Tools ----------

CODE = _text("Захиалга/бүртгэлийн төлбөрийн код")
SEARCH = _text("Хайх үг")


def _overview_tools():
    return [
        Tool("get_dashboard", "Ерөнхий тойм: тасалбарын борлуулалт, тэмцээний бүртгэл, орлого, зарлага, сүүлийн 30 хоног.",
             "GET", "admin/dashboard/"),
        Tool("get_finance", "Санхүүгийн тойм: орлого, зарлага ангиллаар, буцаалт, цэвэр дүн.", "GET", "admin/finance/"),
    ]


def _content_tools():
    return [
        Tool("get_event", "Арга хэмжээний нэр, огноо, цаг.", "GET", "admin/event/"),
        _update("update_event", "Арга хэмжээний мэдээллийг засна (сайтад шууд харагдана).", "admin/event/", s.EventSerializer),
        Tool("list_program", "Хөтөлбөрийн жагсаалт.", "GET", "admin/program/"),
        _create("create_program_item", "Хөтөлбөрт мөр нэмнэ.", "admin/program/", s.ProgramItemSerializer),
        _update("update_program_item", "Хөтөлбөрийн мөрийг засна.", "admin/program/{id}/", s.ProgramItemSerializer),
        Tool("delete_program_item", "Хөтөлбөрийн мөрийг бүрмөсөн устгана.", "DELETE", "admin/program/{id}/", destructive=True),
        Tool("list_faq", "Түгээмэл асуултууд.", "GET", "admin/faq/"),
        _create("create_faq", "Түгээмэл асуулт нэмнэ.", "admin/faq/", s.FaqItemSerializer),
        _update("update_faq", "Түгээмэл асуултыг засна.", "admin/faq/{id}/", s.FaqItemSerializer),
        Tool("delete_faq", "Түгээмэл асуултыг бүрмөсөн устгана.", "DELETE", "admin/faq/{id}/", destructive=True),
    ]


def _ticket_tools():
    return [
        Tool("list_ticket_types", "Тасалбарын төрлүүд: үнэ, хязгаар, борлуулалт.", "GET", "admin/ticket-types/"),
        _create("create_ticket_type", "Тасалбарын төрөл нэмнэ.", "admin/ticket-types/", s.TicketTypeSerializer),
        _update("update_ticket_type", "Тасалбарын төрлийг засна.", "admin/ticket-types/{id}/", s.TicketTypeSerializer),
        Tool("list_promo_codes", "Промо кодууд, ашиглалт.", "GET", "admin/promo-codes/"),
        _create("create_promo_code", "Промо код үүсгэнэ.", "admin/promo-codes/", s.PromoCodeSerializer),
        _update("update_promo_code", "Промо кодыг засна.", "admin/promo-codes/{id}/", s.PromoCodeSerializer),
        Tool("delete_promo_code", "Ашиглагдаагүй промо кодыг устгана.", "DELETE", "admin/promo-codes/{id}/", destructive=True),
        Tool("list_orders", "Тасалбарын захиалгууд. Цуцлагдсан захиалга жагсаалтад орохгүй.", "GET", "admin/orders/", {
            "q": _text("Төлбөрийн код, тасалбарын дугаар, утас, имэйлээр хайна"),
            "status": _enum([c for c in OrderStatus.choices if c[0] != OrderStatus.CANCELLED]),
            "ticket_type": INTEGER, "promo_code": {"type": "integer", "description": "Промо кодын id"},
            "gift": {"type": "boolean", "description": "true бол зөвхөн үнэгүй олгосон"}, **PAGE,
        }),
        Tool("get_order", "Нэг захиалгын дэлгэрэнгүй (цуцлагдсан ч харагдана).", "GET", "admin/orders/{id}/"),
        Tool("cancel_order", "Төлөгдөөгүй эсвэл үнэгүй олгосон захиалгыг цуцална.", "POST", "admin/orders/{id}/cancel/",
             destructive=True),
        Tool("reactivate_order", "Цуцлагдсан захиалгыг сэргээнэ.", "POST", "admin/orders/{id}/reactivate/", destructive=True),
        Tool("resend_ticket_email", "Тасалбарын QR имэйлийг худалдан авагчид дахин илгээнэ.", "POST",
             "admin/orders/{id}/resend-email/", destructive=True),
        Tool("find_user", "Бүртгэлтэй хэрэглэгчийг яг таарах имэйл эсвэл утсаар олно.", "GET", "admin/orders/gift-recipient/",
             {"q": _text("Имэйл эсвэл утас")}, ("q",)),
        Tool("gift_tickets", "Бүртгэлтэй хэрэглэгчид үнэгүй тасалбар олгож, QR имэйл илгээнэ.", "POST", "admin/orders/gift/", {
            "ticket_type": {"type": "integer", "description": "Тасалбарын төрлийн id"},
            "quantity": {"type": "integer", "minimum": 1},
            "user": _text("Хүлээн авагчийн имэйл эсвэл утас"), "note": _text("Тэмдэглэл"),
        }, ("ticket_type", "quantity", "user"), destructive=True),
    ]


def _contest_tools():
    return [
        Tool("list_contests", "Тэмцээнүүд: тохиргоо, удирдамж, бүртгэлийн тоо.", "GET", "admin/contests/"),
        _create("create_contest", "Тэмцээн нэмнэ.", "admin/contests/", s.ContestSerializer),
        _update("update_contest", "Тэмцээний тохиргоо, удирдамжийг засна (OPTCG-д update_optcg_settings).",
                "admin/contests/{id}/", s.ContestSerializer),
        Tool("list_registrations", "Тэмцээний бүртгэлүүд (OPTCG орно).", "GET", "admin/registrations/", {
            "q": _text("Баг, гишүүний нэр, төлбөрийн код, утас, имэйлээр хайна"), "contest": INTEGER,
            "status": _enum(PaymentStatus.choices), "materials_status": _enum(MaterialsStatus.choices),
            "member_count": INTEGER, **PAGE,
        }),
        Tool("get_registration", "Нэг бүртгэлийн дэлгэрэнгүй.", "GET", "admin/registrations/{id}/"),
        Tool("cancel_registration", "Төлөгдөөгүй бүртгэлийг цуцална.", "POST", "admin/registrations/{id}/cancel/",
             destructive=True),
        Tool("reactivate_registration", "Цуцлагдсан бүртгэлийг сэргээнэ.", "POST", "admin/registrations/{id}/reactivate/",
             destructive=True),
        Tool("review_materials", "Багийн илгээсэн материалыг баталгаажуулна, эсвэл засуулахаар буцаана. "
             "Буцаахад шалтгааныг багт имэйл/SMS-ээр илгээнэ.", "POST", "admin/registrations/{id}/materials-review/", {
                 "status": {"type": "string", "enum": [MaterialsStatus.APPROVED.value, MaterialsStatus.REJECTED.value]},
                 "note": _text("rejected үед заавал: юуг засах"),
             }, ("status",), destructive=True),
        Tool("get_optcg", "One Piece TCG тэмцээний тохиргоо, тоглогчид.", "GET", "optcg/admin/"),
        _update("update_optcg_settings", "One Piece TCG тэмцээний тохиргоог засна.", "optcg/admin/", s.ContestSerializer,
                SETTINGS_FIELDS),
    ]


def _finance_tools():
    income_kinds = [
        *Payment.Kind.choices, *IncomeCategory.choices, ("unclassified", "Ангилаагүй"), (EXCLUDED_INCOME, "Хамааралгүй"),
    ]
    # «Буцаалт» ангиллыг систем өөрөө тавьдаг.
    expense_categories = [c for c in ExpenseCategory.choices if c[0] != ExpenseCategory.REFUND]
    return [
        Tool("list_statements", "Импортлосон банкны хуулгууд.", "GET", "admin/statements/", PAGE),
        Tool("list_transactions", "Банкны гүйлгээнүүд.", "GET", "admin/transactions/", {
            "q": _text("Гүйлгээний утга, харьцсан дансаар хайна"),
            "direction": {"type": "string", "enum": ["in", "out"]}, "status": _enum(TxnStatus.choices),
            "kind": _enum(income_kinds, "Орлогын төрөл."),
            "category": _enum(ExpenseCategory.choices, "Зарлагын ангилал."), **PAGE,
        }),
        Tool("match_transaction", "Орлогын гүйлгээг захиалга/бүртгэлийн төлбөрт гараар холбоно. Төлбөр гүйцвэл тасалбар "
             "үүсч имэйл илгээгдэнэ.", "POST", "admin/transactions/{id}/match/", {"code": CODE}, ("code",), destructive=True),
        Tool("rematch_transaction", "Орлогын гүйлгээг кодоор нь автоматаар дахин тааруулна.", "POST",
             "admin/transactions/{id}/rematch/", destructive=True),
        Tool("categorize_income", "Тасалбар/тэмцээний бус орлогыг ангилна.", "POST", "admin/transactions/{id}/categorize/",
             {"category": _enum([*IncomeCategory.choices, (EXCLUDED_INCOME, "Хамааралгүй")])}, ("category",)),
        Tool("reassign_payment", "Буруу кодод холбогдсон төлбөрийг зөв захиалга/бүртгэл рүү шилжүүлнэ.", "POST",
             "admin/transactions/{id}/reassign/", {"code": CODE, "note": STRING}, ("code",), destructive=True),
        Tool("link_refund_transaction", "Банкны зарлагын гүйлгээг буцаалт гэж бүртгэнэ. Захиалга цуцлагдаж болзошгүй тул "
             "эхлээд preview_refund дуудна.", "POST", "admin/transactions/{id}/refund/",
             {"code": CODE, "reason": STRING}, ("code",), destructive=True),
        Tool("list_refunds", "Буцаалтууд.", "GET", "admin/refunds/",
             {"pending": {"type": "boolean", "description": "true бол банкны зарлагатай нийлээгүй нь"}}),
        Tool("preview_refund", "Буцаалт хийвэл захиалга/бүртгэл цуцлагдах эсэхийг урьдчилан харна (юу ч өөрчлөхгүй).", "GET",
             "admin/refunds/preview/", {
                 "code": CODE, "amount": {"type": "integer", "minimum": 1},
                 "link": {"type": "boolean", "description": "true: банкны зарлагын мөрөөс (link_refund_transaction)"},
             }, ("code", "amount")),
        Tool("create_refund", "Буцаалтыг урьдчилан бүртгэнэ. Мөнгө шилжүүлэхгүй, гэхдээ захиалга цуцлагдаж болзошгүй тул "
             "эхлээд preview_refund дуудна.", "POST", "admin/refunds/",
             {"code": CODE, "amount": {"type": "integer", "minimum": 1}, "reason": STRING}, ("code", "amount"), destructive=True),
        Tool("list_expenses", "Зарлагууд.", "GET", "admin/expenses/",
             {"q": SEARCH, "category": _enum(ExpenseCategory.choices), **PAGE}),
        Tool("update_expense", "Зарлагын ангилал, зориулалт, тэмдэглэлийг засна.", "PATCH", "admin/expenses/{id}/",
             {"category": _enum(expense_categories), "purpose": STRING, "note": STRING}),
    ]


@cache
def all_tools() -> dict[str, Tool]:
    groups = (_overview_tools(), _content_tools(), _ticket_tools(), _contest_tools(), _finance_tools())
    return {tool.name: tool for group in groups for tool in group}


# ---------- Дуудах ----------

_PYTHON_TYPES = {"integer": int, "boolean": bool, "string": str, "null": type(None)}


def _has_type(value, type_name: str) -> bool:
    if type_name == "integer" and isinstance(value, bool):
        return False
    return isinstance(value, _PYTHON_TYPES[type_name])


def validate(tool: Tool, arguments) -> None:
    """Схемийн суурь шалгалт. Талбарын утгын дүрмийг API-ийн serializer шалгана."""
    if not isinstance(arguments, dict):
        raise InvalidArguments("arguments нь object байх ёстой.")
    schema = tool.definition()["inputSchema"]
    missing = [name for name in schema["required"] if name not in arguments]
    if missing:
        raise InvalidArguments(f"Дутуу утга: {', '.join(missing)}")
    for name, value in arguments.items():
        prop = schema["properties"].get(name)
        if prop is None:
            raise InvalidArguments(f"Танигдаагүй утга: {name}")
        types = prop.get("type", [])
        types = [types] if isinstance(types, str) else types
        if types and not any(_has_type(value, t) for t in types):
            raise InvalidArguments(f"{name}: төрөл нь {' эсвэл '.join(types)} байх ёстой.")
        if "enum" in prop and value not in prop["enum"]:
            raise InvalidArguments(f"{name}: боломжит утга {prop['enum']}")
        if _has_type(value, "integer") and not prop.get("minimum", value) <= value <= prop.get("maximum", value):
            raise InvalidArguments(f"{name}: утга хязгаараас гадуур байна.")


def _query(tool: Tool, values: dict) -> str:
    if "page_size" in tool.properties:
        values = {"page_size": DEFAULT_PAGE_SIZE, **values}
    return urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in values.items()})


def _internal_request(outer, tool: Tool, path: str, values: dict) -> WSGIRequest:
    body = b"" if tool.read_only else JSONRenderer().render(values)
    return WSGIRequest({
        **{k: outer.META[k] for k in ("SERVER_NAME", "SERVER_PORT", "HTTP_HOST", "REMOTE_ADDR") if k in outer.META},
        "REQUEST_METHOD": tool.method,
        "PATH_INFO": path,
        "QUERY_STRING": _query(tool, values) if tool.read_only else "",
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": BytesIO(body),
        "wsgi.url_scheme": outer.scheme,
    })


def call(tool: Tool, arguments: dict, *, user, outer) -> ToolResult:
    """Админы API-г `user`-ийн эрхээр дуудна. `arguments`-ийг эхлээд `validate`-аар шалгасан байх ёстой."""
    path = f"/{settings.URL_PREFIX}api/" + tool.path.format(**{p: arguments[p] for p in tool.path_params})
    values = {k: v for k, v in arguments.items() if k not in tool.path_params}
    request = _internal_request(outer, tool, path, values)
    request._force_auth_user = user  # DRF: token-ийг MCP давхаргад аль хэдийн шалгасан
    view, args, kwargs = resolve(path)
    response = view(request, *args, **kwargs)
    data = {"ok": True} if response.data is None else response.data
    return ToolResult(JSONRenderer().render(data).decode(), response.status_code)
