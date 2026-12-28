import re

from rest_framework import serializers

from apps.contest.models import COSPLAY_SLUG, SEPARATE_SITE_SLUGS, Contest, ContestMember, ContestRegistration, FormType
from apps.contest.materials import MAX_MB, clean_slots, files_data, public_slot
from apps.contest.rules import clean_rules
from apps.events.models import Event, FaqItem, ProgramItem
from apps.payments.models import BankStatement, BankTransaction, Expense, ExpenseCategory, Refund
from apps.tickets.models import PROMO_CODE_RE, PromoCode, Ticket, TicketOrder, TicketType, normalize_promo_code


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        # Байршил админаас засагдахгүй — кодонд тогтмол (apps/events/venue.py).
        fields = ["id", "name", "slug", "date", "start_time", "end_time", "date_tba"]
        read_only_fields = ["id", "slug"]

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "Дуусах цаг эхлэх цагаас хойш байх ёстой."})
        return attrs


class ProgramItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramItem
        fields = ["id", "start_time", "end_time", "title", "description", "stage",
                  "title_en", "description_en", "stage_en", "is_published"]


class FaqItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = FaqItem
        fields = ["id", "question", "answer", "question_en", "answer_en", "position", "is_published"]


class ContestSerializer(serializers.ModelSerializer):
    registered = serializers.IntegerField(read_only=True)
    paid = serializers.IntegerField(read_only=True)
    form_type_label = serializers.CharField(source="get_form_type_display", read_only=True)
    has_registration = serializers.BooleanField(read_only=True)
    # Өөрийн сайттай (OPTCG): энд зөвхөн бүртгэл нь харагдана, тохиргоог /<slug>/admin-аас засна.
    separate_site = serializers.SerializerMethodField()
    state = serializers.SerializerMethodField()
    rules = serializers.JSONField(required=False)
    rules_en = serializers.JSONField(required=False)
    material_slots = serializers.JSONField(required=False)

    def validate_material_slots(self, value):
        return clean_slots(value)

    def validate_form_type(self, value):
        # Бүртгэлтэй тэмцээний маягтыг солибол бүртгэлүүд нь өөр маягтаар уншигдах тул хориглоно.
        if self.instance is not None and value != self.instance.form_type and self.instance.registrations.exists():
            raise serializers.ValidationError("Бүртгэлтэй тэмцээний маягтыг солих боломжгүй.")
        return value

    def validate(self, attrs):
        # Сайтаар зөвхөн косплей тэмцээн бүртгэл авна. Хуучин тэмцээний бусад тохиргоог засахад саадгүй байхаар
        # маягтыг шинээр сонгох үед л шалгана.
        form_type = attrs.get("form_type")
        slug = attrs.get("slug", getattr(self.instance, "slug", None))
        changed = self.instance is None or form_type != self.instance.form_type
        if self.instance is None and slug in SEPARATE_SITE_SLUGS:
            raise serializers.ValidationError({"slug": "Энэ тэмцээн өөрийн тусдаа сайттай."})
        if form_type == FormType.TCG_PLAYER and changed or (
            form_type == FormType.COSPLAY_TEAM and changed and slug != COSPLAY_SLUG
        ):
            raise serializers.ValidationError({"form_type": "Сайтаар зөвхөн косплей тэмцээний бүртгэл авна."})
        return attrs

    def validate_rules(self, value):
        return self._merge_rules(value, "rules")

    def validate_rules_en(self, value):
        return self._merge_rules(value, "rules_en")

    def _merge_rules(self, value, field):
        # Хэсэгчлэн засна: ирсэн түлхүүрийг шинэчилж, бусдыг нь хадгална.
        cleaned = clean_rules(value)
        if self.instance is None:
            return cleaned
        return {**(getattr(self.instance, field) or {}), **cleaned}

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["rules"] = obj.effective_rules
        data["rules_en"] = obj.effective_rules_en
        data["material_slots"] = [public_slot(s) for s in obj.material_slots or []]
        data["material_max_mb"] = MAX_MB
        return data

    def get_separate_site(self, obj):
        return obj.slug in SEPARATE_SITE_SLUGS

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
            "id", "name", "name_en", "slug", "rules", "rules_en", "form_type", "form_type_label", "has_registration", "fee",
            "registration_open", "registration_deadline", "materials_deadline", "material_slots", "max_teams", "is_published",
            "position", "registered", "paid", "state", "separate_site",
        ]


class MemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContestMember
        fields = ["id", "name", "character", "fandom"]


def _payments(obj):
    return [
        {
            "amount": int(p.amount),
            "posted_at": p.posted_at,
            "method": p.get_method_display(),
            "description": p.description,
        }
        for p in obj.payments.all()
    ]


def _refunds(obj):
    return [
        {
            "id": r.id,
            "amount": int(r.amount),
            "reason": r.reason,
            "created_at": r.created_at,
            "settled": r.transaction_id is not None,
        }
        for r in obj.refunds.all()
    ]


def _target_label(target) -> str:
    if isinstance(target, TicketOrder):
        return f"{target.ticket_type.name} ×{target.quantity}"
    return target.team_name


class RegistrationSerializer(serializers.ModelSerializer):
    contest_name = serializers.CharField(source="contest.name", read_only=True)
    user_email = serializers.CharField(source="user.email", read_only=True, default="")
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    performance_label = serializers.SerializerMethodField()
    # Ганцаарчилсан (OPTCG) бүртгэл: team_name нь тоглогчийн нэр, гишүүн нэг, дүр/материалгүй.
    is_individual = serializers.SerializerMethodField()
    has_materials = serializers.SerializerMethodField()
    paid_amount = serializers.IntegerField(read_only=True)
    refunded_amount = serializers.IntegerField(read_only=True)
    refunds = serializers.SerializerMethodField()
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
            "paid_amount", "refunded_amount", "remaining_amount", "covered_members", "status", "status_label", "created_at", "paid_at", "payments",
            "refunds",
            "materials_status", "materials_status_label", "materials_note", "materials_submitted_at",
            "files", "is_individual", "has_materials",
        ]

    def get_performance_label(self, obj):
        return "" if obj.contest.form_type == FormType.TCG_PLAYER else obj.performance_label

    def get_is_individual(self, obj):
        return obj.contest.form_type == FormType.TCG_PLAYER

    def get_has_materials(self, obj):
        return bool(obj.contest.material_slots)

    def get_payments(self, obj):
        return _payments(obj)

    def get_refunds(self, obj):
        return _refunds(obj)

    def get_files(self, obj):
        return files_data(obj)


class TicketTypeSerializer(serializers.ModelSerializer):
    reserved = serializers.IntegerField(read_only=True)
    paid = serializers.IntegerField(read_only=True)
    used = serializers.IntegerField(read_only=True)
    gift = serializers.IntegerField(read_only=True)
    paid_people = serializers.IntegerField(read_only=True)
    used_people = serializers.IntegerField(read_only=True)
    discount_status = serializers.CharField(read_only=True)

    class Meta:
        model = TicketType
        fields = [
            "id", "name", "name_en", "description", "description_en", "price", "original_price",
            "discount_price", "discount_start", "discount_end", "discount_status",
            "people_per_ticket", "sales_limit", "sales_end", "max_per_order",
            "allows_promo", "is_active", "reserved", "paid", "used", "gift", "paid_people", "used_people",
        ]

    def validate(self, attrs):
        def value(name):
            return attrs.get(name, getattr(self.instance, name, None))

        price, original_price = value("price") or 0, value("original_price")
        if original_price is not None and original_price <= price:
            raise serializers.ValidationError({"original_price": "Одоогийн үнээс их байх ёстой. Хямдралгүй бол хоосон үлдээнэ үү."})
        self._validate_discount(price, value("discount_price"), value("discount_start"), value("discount_end"))
        return attrs

    @staticmethod
    def _validate_discount(price, discount_price, start, end):
        """Хугацаатай хямдрал: гурван талбар бүгд бөглөгдсөн эсвэл бүгд хоосон."""
        if discount_price is None and start is None and end is None:
            return
        if discount_price is None:
            raise serializers.ValidationError({"discount_price": "Хямдралын үнийг оруулна уу."})
        if discount_price >= price:
            raise serializers.ValidationError({"discount_price": "Хямдралын үнэ ердийн үнээс бага байх ёстой."})
        if start is None or end is None:
            raise serializers.ValidationError({"discount_start": "Хямдрал эхлэх, дуусах хугацааг хоёуланг нь оруулна уу."})
        if end <= start:
            raise serializers.ValidationError({"discount_end": "Дуусах хугацаа эхлэхээс хойш байх ёстой."})


class PromoCodeSerializer(serializers.ModelSerializer):
    # Model-ийн regex validator жижиг үсгийг татгалзах тул томруулсны дараа validate_code-д шалгана.
    code = serializers.CharField(max_length=30)
    # Цуцлагдаагүй захиалга (= ашигласан тоо), үүнээс төлбөр нь баталгаажсан, тэдгээрт олгосон нийт хөнгөлөлт.
    used = serializers.IntegerField(read_only=True)
    paid = serializers.IntegerField(read_only=True)
    discount_total = serializers.IntegerField(read_only=True)

    class Meta:
        model = PromoCode
        fields = [
            "id", "code", "discount_type", "discount_value", "usage_limit", "is_active", "note", "created_at",
            "used", "paid", "discount_total",
        ]
        read_only_fields = ["created_at"]
        # (event, code) unique-ийг validate_code-д шалгана (event нь perform_create-д тавигдана).
        validators = []

    def validate_code(self, value):
        value = normalize_promo_code(value)
        if not re.fullmatch(PROMO_CODE_RE, value):
            raise serializers.ValidationError("Код 3-30 тэмдэгт: латин үсэг, тоо, «-», «_» л байна.")
        event = self.context["event"]
        dup = PromoCode.objects.filter(event=event, code=value)
        if self.instance:
            dup = dup.exclude(pk=self.instance.pk)
        if dup.exists():
            raise serializers.ValidationError("Ийм промо код аль хэдийн байна.")
        return value

    def validate(self, attrs):
        kind = attrs.get("discount_type", getattr(self.instance, "discount_type", None))
        value = attrs.get("discount_value", getattr(self.instance, "discount_value", None))
        if kind == PromoCode.DiscountType.PERCENT and value is not None and value > 100:
            raise serializers.ValidationError({"discount_value": "Хувь 1-100 хооронд байна."})
        if self.instance and self.instance.orders.exists():
            # Ашиглагдсан кодын нэрийг солих нь захиалгын түүхийг төөрөгдүүлнэ — шинэ код үүсгэнэ.
            if "code" in attrs and attrs["code"] != self.instance.code:
                raise serializers.ValidationError({"code": "Ашиглагдсан кодын нэрийг солих боломжгүй. Шинэ код үүсгэнэ үү."})
        return attrs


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
    refunded_amount = serializers.IntegerField(read_only=True)
    payments = serializers.SerializerMethodField()
    refunds = serializers.SerializerMethodField()
    ticket = IssuedTicketSerializer(read_only=True)
    promo_code = serializers.CharField(source="promo_code.code", read_only=True, default="")

    class Meta:
        model = TicketOrder
        fields = [
            "id", "payment_code", "ticket",
            "ticket_type_name", "quantity", "people", "unit_price", "promo_code", "discount_amount", "amount_due", "paid_amount", "refunded_amount", "buyer_name", "phone", "email",
            "user_email", "status", "status_label", "created_at", "expires_at", "paid_at", "payments", "refunds",
            "is_gift", "gift_note", "issued_by",
        ]

    def get_payments(self, obj):
        return _payments(obj)

    def get_refunds(self, obj):
        return _refunds(obj)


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
    refund = serializers.SerializerMethodField()

    class Meta:
        model = BankTransaction
        fields = [
            "id", "posted_at", "direction", "amount", "withheld_fee", "balance", "counterparty", "description",
            "status", "status_label", "review_note", "suggested_code", "income_category",
            "income_category_label", "payment", "expense", "refund",
        ]

    def get_refund(self, obj):
        r = getattr(obj, "refund", None) if obj.direction == "out" else None
        if r is None:
            return None
        return {"id": r.id, "code": r.target.payment_code, "label": _target_label(r.target), "reason": r.reason,
                "kind_label": r.get_kind_display()}

    def get_expense(self, obj):
        e = getattr(obj, "expense", None) if obj.direction == "out" else None
        if e is None:
            return None
        return {"id": e.id, "category": e.category, "category_label": e.get_category_display(), "purpose": e.purpose}

    def get_payment(self, obj):
        p = getattr(obj, "payment", None)
        if p is None:
            return None
        return {"kind": p.kind, "kind_label": p.get_kind_display(), "code": p.target_code, "label": _target_label(p.target)}


class ExpenseSerializer(serializers.ModelSerializer):
    posted_at = serializers.DateTimeField(source="transaction.posted_at", read_only=True)
    amount = serializers.DecimalField(source="transaction.amount", max_digits=16, decimal_places=2, read_only=True)
    counterparty = serializers.CharField(source="transaction.counterparty", read_only=True)
    description = serializers.CharField(source="transaction.description", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Expense
        fields = ["id", "posted_at", "amount", "counterparty", "description", "category", "category_label", "purpose", "note"]

    def validate_category(self, value):
        """«Буцаалт» ангилал зөвхөн буцаалттай холбогдоход тавигдана, түүнийг гараар солихгүй."""
        is_refund = self.instance is not None and Refund.objects.filter(transaction_id=self.instance.transaction_id).exists()
        if is_refund and value != ExpenseCategory.REFUND:
            raise serializers.ValidationError("Буцаалттай холбогдсон зарлагын ангиллыг өөрчлөхгүй.")
        if not is_refund and value == ExpenseCategory.REFUND:
            raise serializers.ValidationError("Буцаалтыг «Буцаалт бүртгэх»-ээр код оруулж бүртгэнэ.")
        return value


class RefundSerializer(serializers.ModelSerializer):
    code = serializers.SerializerMethodField()
    label = serializers.SerializerMethodField()
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    created_by = serializers.CharField(source="created_by.email", read_only=True, default="")
    transaction_posted_at = serializers.DateTimeField(source="transaction.posted_at", read_only=True, default=None)

    class Meta:
        model = Refund
        fields = ["id", "kind", "kind_label", "code", "label", "amount", "reason", "created_by", "created_at",
                  "transaction", "transaction_posted_at"]

    def get_code(self, obj):
        return obj.target.payment_code

    def get_label(self, obj):
        return _target_label(obj.target)
