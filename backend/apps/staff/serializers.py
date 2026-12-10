from rest_framework import serializers

from apps.contest.models import Contest, ContestMember, ContestRegistration
from apps.contest.materials import MAX_MB, clean_slots, files_data, public_slot
from apps.contest.rules import clean_rules
from apps.events.maps import embed_src, map_link
from apps.events.models import Event, FaqItem, ProgramItem
from apps.payments.models import BankStatement, BankTransaction, Expense
from apps.tickets.models import Ticket, TicketOrder, TicketType


class EventSerializer(serializers.ModelSerializer):
    # Бүтэн <iframe> кодыг ч хүлээн авч src-г нь хадгална (URLField-ийн шалгалтаас өмнө).
    map_embed = serializers.CharField(required=False, allow_blank=True)
    map_link = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id", "name", "slug", "date", "start_time", "end_time", "venue", "address",
            "map_embed", "map_link", "date_tba", "venue_tba",
        ]
        read_only_fields = ["id", "slug"]

    def get_map_link(self, obj):
        return map_link(obj.map_embed, obj.venue)

    def validate_map_embed(self, value):
        try:
            src = embed_src(value)
        except ValueError as e:
            raise serializers.ValidationError(str(e)) from e
        if len(src) > Event._meta.get_field("map_embed").max_length:
            raise serializers.ValidationError("Embed холбоос хэт урт байна.")
        return src

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "Дуусах цаг эхлэх цагаас хойш байх ёстой."})
        return attrs


class ProgramItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramItem
        fields = ["id", "start_time", "end_time", "title", "description", "stage", "is_published"]


class FaqItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = FaqItem
        fields = ["id", "question", "answer", "position", "is_published"]


class ContestSerializer(serializers.ModelSerializer):
    registered = serializers.IntegerField(read_only=True)
    paid = serializers.IntegerField(read_only=True)
    form_type_label = serializers.CharField(source="get_form_type_display", read_only=True)
    state = serializers.SerializerMethodField()
    rules = serializers.JSONField(required=False)
    material_slots = serializers.JSONField(required=False)

    def validate_material_slots(self, value):
        return clean_slots(value)

    def validate_form_type(self, value):
        # Бүртгэлтэй тэмцээний маягтыг солибол бүртгэлүүд нь өөр маягтаар уншигдах тул хориглоно.
        if self.instance is not None and value != self.instance.form_type and self.instance.registrations.exists():
            raise serializers.ValidationError("Бүртгэлтэй тэмцээний маягтыг солих боломжгүй.")
        return value

    def validate_rules(self, value):
        # Хэсэгчлэн засна: ирсэн түлхүүрийг шинэчилж, бусдыг нь хадгална.
        cleaned = clean_rules(value)
        if self.instance is None:
            return cleaned
        return {**(self.instance.rules or {}), **cleaned}

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["rules"] = obj.effective_rules
        data["material_slots"] = [public_slot(s) for s in obj.material_slots or []]
        data["material_max_mb"] = MAX_MB
        return data

    def get_state(self, obj):
        """Хэрэглэгчид тэмцээн ямар төлөвтэй харагдаж байгааг тайлбартай нь буцаана."""
        from django.utils import timezone

        if not obj.is_published:
            return {"code": "hidden", "label": "Сайтад харагдахгүй", "hint": "«Сайтад харуулах»-ыг чагтлаагүй."}
        if not obj.has_registration:
            return {"code": "open", "label": "Удирдамж зарлагдсан", "hint": "Сайтад зөвхөн удирдамж харагдана, бүртгэл сайтаар авахгүй."}
        if not obj.registration_open:
            return {"code": "closed", "label": "Бүртгэл хаалттай", "hint": "Хэрэглэгчид «Тун удахгүй нээгдэнэ» гэж харагдана."}
        if obj.registration_deadline and timezone.now() > obj.registration_deadline:
            return {"code": "expired", "label": "Бүртгэлийн хугацаа дууссан", "hint": "Бүртгэл хаагдах хугацаа өнгөрсөн."}
        if obj.is_full:
            return {"code": "expired", "label": "Бүртгэл дүүрсэн", "hint": f"{obj.max_teams} баг бүртгүүлсэн."}
        if obj.fee == 0:
            return {"code": "open", "label": "Бүртгэл нээлттэй", "hint": "Анхаар: хураамж 0₮ тул бүртгэл шууд «төлсөн» болно."}
        return {"code": "open", "label": "Бүртгэл нээлттэй", "hint": "Хэрэглэгчид бүртгүүлж болно."}

    class Meta:
        model = Contest
        fields = [
            "id", "name", "slug", "rules", "form_type", "form_type_label", "fee",
            "registration_open", "registration_deadline", "materials_deadline", "material_slots", "max_teams", "is_published",
            "position", "registered", "paid", "state",
        ]


class MemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContestMember
        fields = ["id", "name", "character", "fandom"]


def _payments(obj):
    return [
        {
            "amount": int(p.amount),
            "posted_at": p.transaction.posted_at,
            "method": p.get_method_display(),
            "description": p.transaction.description,
        }
        for p in obj.payments.all()
    ]


class RegistrationSerializer(serializers.ModelSerializer):
    contest_name = serializers.CharField(source="contest.name", read_only=True)
    user_email = serializers.CharField(source="user.email", read_only=True, default="")
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    performance_label = serializers.CharField(read_only=True)
    paid_amount = serializers.IntegerField(read_only=True)
    remaining_amount = serializers.IntegerField(read_only=True)
    covered_members = serializers.IntegerField(read_only=True)
    members = MemberSerializer(many=True, read_only=True)
    payments = serializers.SerializerMethodField()
    materials_status_label = serializers.CharField(source="get_materials_status_display", read_only=True)
    files = serializers.SerializerMethodField()

    class Meta:
        model = ContestRegistration
        fields = [
            "id", "contest", "contest_name", "team_name", "contact_email", "contact_phone", "user_email",
            "member_count", "performance_label", "members", "payment_code", "fee_per_member", "amount_due",
            "paid_amount", "remaining_amount", "covered_members", "status", "status_label", "created_at", "paid_at", "payments",
            "materials_status", "materials_status_label", "materials_note", "materials_submitted_at",
            "files",
        ]

    def get_payments(self, obj):
        return _payments(obj)

    def get_files(self, obj):
        return files_data(obj)


class TicketTypeSerializer(serializers.ModelSerializer):
    reserved = serializers.IntegerField(read_only=True)
    paid = serializers.IntegerField(read_only=True)
    used = serializers.IntegerField(read_only=True)
    gift = serializers.IntegerField(read_only=True)
    paid_people = serializers.IntegerField(read_only=True)
    used_people = serializers.IntegerField(read_only=True)

    class Meta:
        model = TicketType
        fields = [
            "id", "name", "description", "price", "people_per_ticket", "sales_limit", "sales_end", "max_per_order",
            "is_active", "reserved", "paid", "used", "gift", "paid_people", "used_people",
        ]


class IssuedTicketSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Ticket
        fields = ["number", "quantity", "status", "status_label", "used_at", "email_sent_at"]


class TicketOrderSerializer(serializers.ModelSerializer):
    issued_by = serializers.CharField(source="issued_by.email", read_only=True, default="")
    ticket_type_name = serializers.CharField(source="ticket_type.name", read_only=True)
    user_email = serializers.CharField(source="user.email", read_only=True, default="")
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    paid_amount = serializers.IntegerField(read_only=True)
    payments = serializers.SerializerMethodField()
    ticket = IssuedTicketSerializer(read_only=True)

    class Meta:
        model = TicketOrder
        fields = [
            "id", "payment_code", "ticket",
            "ticket_type_name", "quantity", "people", "amount_due", "paid_amount", "phone", "email",
            "user_email", "status", "status_label", "created_at", "expires_at", "paid_at", "payments",
            "is_gift", "gift_note", "issued_by",
        ]

    def get_payments(self, obj):
        return _payments(obj)


class GiftTicketSerializer(serializers.Serializer):
    """Админ үнэгүй тасалбар олгох маягт — зөвхөн бүртгэлтэй хэрэглэгчид (имэйл эсвэл утсаар нь олно)."""

    ticket_type = serializers.PrimaryKeyRelatedField(queryset=TicketType.objects.all())
    quantity = serializers.IntegerField(min_value=1)
    user = serializers.CharField(max_length=254)
    note = serializers.CharField(max_length=200, allow_blank=True, required=False, default="")

    def validate_user(self, value):
        user = find_user(value)
        if user is None:
            raise serializers.ValidationError("Ийм имэйл эсвэл утастай бүртгэлтэй хэрэглэгч олдсонгүй.")
        return user


def find_user(value: str):
    """Имэйл эсвэл утасны дугаараар бүртгэлтэй, идэвхтэй хэрэглэгчийг олно."""
    from apps.accounts.models import User
    from apps.accounts.validators import normalize_phone

    value = (value or "").strip()
    if not value:
        return None
    users = User.objects.filter(is_active=True)
    if "@" in value:
        return users.filter(email__iexact=value).first()
    return users.filter(phone=normalize_phone(value)).first()


class GiftRecipientSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField()
    phone = serializers.CharField()
    full_name = serializers.CharField()


class StatementSerializer(serializers.ModelSerializer):
    imported_by = serializers.CharField(source="imported_by.email", read_only=True, default="")

    class Meta:
        model = BankStatement
        fields = [
            "id", "file_name", "account_number", "period_start", "period_end", "opening_balance",
            "closing_balance", "total_credit", "total_debit", "rows_total", "rows_new", "rows_duplicate",
            "warnings", "imported_by", "imported_at",
        ]


class TransactionSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    income_category_label = serializers.CharField(source="get_income_category_display", read_only=True)
    payment = serializers.SerializerMethodField()
    expense = serializers.SerializerMethodField()

    class Meta:
        model = BankTransaction
        fields = [
            "id", "posted_at", "direction", "amount", "balance", "counterparty", "description",
            "status", "status_label", "review_note", "suggested_code", "income_category",
            "income_category_label", "payment", "expense",
        ]

    def get_expense(self, obj):
        e = getattr(obj, "expense", None) if obj.direction == "out" else None
        if e is None:
            return None
        return {"id": e.id, "category": e.category, "category_label": e.get_category_display(), "purpose": e.purpose}

    def get_payment(self, obj):
        p = getattr(obj, "payment", None)
        if p is None:
            return None
        target = p.target
        if p.kind == "contest":
            label = target.team_name
        else:
            label = f"{target.ticket_type.name} ×{target.quantity}"
        return {"kind": p.kind, "kind_label": p.get_kind_display(), "code": p.target_code, "label": label}


class ExpenseSerializer(serializers.ModelSerializer):
    posted_at = serializers.DateTimeField(source="transaction.posted_at", read_only=True)
    amount = serializers.DecimalField(source="transaction.amount", max_digits=16, decimal_places=2, read_only=True)
    counterparty = serializers.CharField(source="transaction.counterparty", read_only=True)
    description = serializers.CharField(source="transaction.description", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Expense
        fields = ["id", "posted_at", "amount", "counterparty", "description", "category", "category_label", "purpose", "note"]
