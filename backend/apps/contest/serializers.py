import re

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.validators import normalize_phone, validate_phone
from apps.events.services import bank_info

from .materials import files_data, public_slot
from .models import MAX_MEMBERS, PERFORMANCE_LABELS, Contest, ContestMember, ContestRegistration, FormType


DUPLICATE_MESSAGE = (
    "Танай багийн бүртгэл аль хэдийн үүссэн байна. Багаа бүртгүүлсэн гишүүнээсээ лавлах эсвэл "
    "зохион байгуулагчтай холбогдоно уу."
)
DUPLICATE_PLAYER_MESSAGE = "Энэ нэр, утсаар аль хэдийн бүртгүүлсэн байна. Зохион байгуулагчтай холбогдоно уу."


def full_message(contest) -> str:
    return f"Бүртгэл дүүрсэн байна ({contest.max_teams} {'тоглогч' if contest.is_solo else 'баг'})."


def _norm(text: str) -> str:
    """Харьцуулахад: жижиг үсэг, зай/тэмдэгтгүй (\"Snow-Squad\" == \"snow squad\")."""
    return re.sub(r"[\W_]+", "", (text or "").casefold())


def find_duplicate(contest, attrs, exclude=None) -> ContestRegistration | None:
    """Ижил баг өөр хэн нэгний нэрээр давхар бүртгүүлж байгаа эсэх.

    Давхардал гэж үзэх: багийн нэр ижил, холбоо барих утас ижил, эсвэл гишүүдийн тоо ижил бөгөөд
    гишүүдийн тал ба түүнээс дээш нь (дүр+фандом эсвэл нэрээр) давхцсан. Ганцаарчилсан тэмцээнд зөвхөн нэр,
    утас хоёулаа ижил бол давхардал (өөр хүмүүсийн нэр, эсвэл эцэг эхийн утас давхцаж болно).
    """
    name = _norm(attrs["team_name"])
    members = attrs["members"]
    roles = {(_norm(m["character"]), _norm(m["fandom"])) for m in members}
    names = {_norm(m["name"]) for m in members}
    threshold = (len(members) + 1) // 2
    active = (
        ContestRegistration.objects.filter(contest=contest)
        .exclude(status="cancelled")
        .prefetch_related("members")
    )
    if exclude is not None:
        active = active.exclude(pk=exclude.pk)
    for reg in active:
        if contest.is_solo:
            if _norm(reg.team_name) == name and reg.contact_phone == attrs["contact_phone"]:
                return reg
            continue
        if _norm(reg.team_name) == name or reg.contact_phone == attrs["contact_phone"]:
            return reg
        if reg.member_count != attrs["member_count"]:
            continue
        existing = list(reg.members.all())
        same_roles = sum((_norm(m.character), _norm(m.fandom)) in roles for m in existing)
        same_names = sum(_norm(m.name) in names for m in existing)
        if same_roles >= threshold or same_names >= threshold:
            return reg
    return None


EDIT_CLOSED_MESSAGE = "Бүртгэлийн хугацаа дууссан тул мэдээллээ засах боломжгүй. Зохион байгуулагчтай холбогдоно уу."


def can_edit(reg) -> bool:
    """Оролцогч бүртгэлийн хугацаанд (бүртгэл нээлттэй, эцсийн хугацаа өнгөрөөгүй) мэдээллээ засаж болно."""
    contest = reg.contest
    return (
        reg.status != "cancelled"
        and contest.registration_open
        and not (contest.registration_deadline and timezone.now() > contest.registration_deadline)
    )


def _registrations_qs():
    return ContestRegistration.objects.select_related("contest").prefetch_related("members", "payments", "refunds", "files")


class ContestSerializer(serializers.ModelSerializer):
    has_registration = serializers.BooleanField(read_only=True)
    is_accepting = serializers.BooleanField(read_only=True)
    is_full = serializers.BooleanField(read_only=True)
    rules = serializers.JSONField(source="effective_rules", read_only=True)
    rules_en = serializers.JSONField(source="effective_rules_en", read_only=True)
    material_slots = serializers.SerializerMethodField()

    class Meta:
        model = Contest
        fields = [
            "slug", "name", "name_en", "rules", "rules_en", "form_type", "fee", "registration_deadline", "materials_deadline",
            "material_slots", "max_teams", "has_registration", "is_full", "is_accepting",
        ]

    def get_material_slots(self, obj):
        return [public_slot(s) for s in obj.material_slots or []]


class ContestMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContestMember
        fields = ["name", "character", "fandom"]


class CosplayTeamRegistrationSerializer(serializers.ModelSerializer):
    """Косплей тэмцээний (багийн) бүртгэлийн маягт."""

    duplicate_message = DUPLICATE_MESSAGE

    contest = serializers.CharField(source="contest.name", read_only=True)
    contest_en = serializers.CharField(source="contest.name_en", read_only=True)
    contest_slug = serializers.CharField(source="contest.slug", read_only=True)
    form_type = serializers.CharField(source="contest.form_type", read_only=True)
    # Загварын сонголтод ганцаарчилсан (1) ч бий — багийн маягтад зөвхөн 3–7.
    member_count = serializers.ChoiceField(choices=[(n, str(n)) for n in PERFORMANCE_LABELS])
    members = ContestMemberSerializer(many=True)
    performance_seconds = serializers.IntegerField(read_only=True)
    performance_label = serializers.CharField(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    paid_amount = serializers.IntegerField(read_only=True)
    remaining_amount = serializers.IntegerField(read_only=True)
    covered_members = serializers.IntegerField(read_only=True)
    bank = serializers.SerializerMethodField()
    materials = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = ContestRegistration
        fields = [
            "id", "contest", "contest_en", "contest_slug", "form_type", "team_name", "contact_email", "contact_phone", "member_count", "members",
            "performance_seconds", "performance_label", "payment_code", "fee_per_member", "amount_due",
            "paid_amount", "remaining_amount", "covered_members", "status", "status_label", "bank", "materials", "created_at",
            "share_token", "can_edit",
        ]
        read_only_fields = ["id", "payment_code", "fee_per_member", "amount_due", "status", "created_at", "share_token"]

    def get_bank(self, obj):
        return bank_info()

    def get_can_edit(self, obj):
        return can_edit(obj)

    def get_materials(self, obj):
        return {
            "status": obj.materials_status,
            "status_label": obj.get_materials_status_display(),
            "note": obj.materials_note,
            "deadline": obj.contest.materials_deadline,
            "submitted_at": obj.materials_submitted_at,
            # Байршуулах хэсгүүд (тэмцээний тохиргоо) ба илгээсэн файлууд
            "slots": [public_slot(s) for s in obj.contest.material_slots or []],
            "files": files_data(obj),
        }

    def validate_contact_phone(self, value):
        validate_phone(value)
        return normalize_phone(value)

    def validate_team_name(self, value):
        return value.strip()

    def validate(self, attrs):
        if self.instance is not None:
            return self._validate_update(attrs)
        contest = self.context["contest"]
        if contest.is_full:
            raise serializers.ValidationError(full_message(contest))
        if not contest.is_accepting:
            raise serializers.ValidationError("Энэ тэмцээний бүртгэл хаагдсан байна.")
        user = self.context["request"].user
        if ContestRegistration.objects.filter(contest=contest, user=user).exclude(status="cancelled").exists():
            raise serializers.ValidationError("Та энэ тэмцээнд бүртгүүлсэн байна.")
        count, members = attrs["member_count"], attrs["members"]
        if len(members) != count or count > MAX_MEMBERS:
            raise serializers.ValidationError({"members": f"{count} гишүүний мэдээлэл оруулна уу."})
        if find_duplicate(contest, attrs):
            raise serializers.ValidationError(self.duplicate_message)
        return attrs

    def _validate_update(self, attrs):
        reg = self.instance
        if not can_edit(reg):
            raise serializers.ValidationError(EDIT_CLOSED_MESSAGE)
        # PUT: бүх талбар ирнэ (views.MyContestRegistrationUpdateView).
        count, members = attrs["member_count"], attrs["members"]
        if len(members) != count or count > MAX_MEMBERS:
            raise serializers.ValidationError({"members": f"{count} гишүүний мэдээлэл оруулна уу."})
        # Төлбөр нь баталгаажсан бол дүн өөрчлөгдөхгүйн тулд гишүүдийн тоог солихгүй.
        if count != reg.member_count and reg.status == "paid" and reg.fee_per_member:
            raise serializers.ValidationError({
                "member_count": "Төлбөр баталгаажсан тул гишүүдийн тоог өөрчлөх боломжгүй. Зохион байгуулагчтай холбогдоно уу."
            })
        if find_duplicate(reg.contest, attrs, exclude=reg):
            raise serializers.ValidationError(self.duplicate_message)
        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        members = validated_data.pop("members", None)
        reg = ContestRegistration.objects.select_for_update().get(pk=instance.pk)
        if not can_edit(reg):
            raise serializers.ValidationError(EDIT_CLOSED_MESSAGE)
        for field, value in validated_data.items():
            setattr(reg, field, value)
        if members is not None:
            reg.members.all().delete()
            ContestMember.objects.bulk_create(
                ContestMember(registration=reg, position=i, **m) for i, m in enumerate(members)
            )
        # Гишүүдийн тоо өөрчлөгдвөл хураамжийг дахин бодож, орсон төлбөрөөр хаагдвал баталгаажуулна.
        reg.amount_due = reg.fee_per_member * reg.member_count
        if reg.status == "pending" and reg.paid_amount >= reg.amount_due:
            reg.status = "paid"
            reg.paid_at = timezone.now()
        reg.save()
        return _registrations_qs().get(pk=reg.pk)

    @transaction.atomic
    def create(self, validated_data):
        members = validated_data.pop("members")
        # Зэрэг бүртгүүлэхэд багийн дээд тоо хэтрэхээс сэргийлж тэмцээний мөрийг түгжээд дахин шалгана.
        contest = Contest.objects.select_for_update().get(pk=self.context["contest"].pk)
        if contest.is_full:
            raise serializers.ValidationError(full_message(contest))
        # validate() түгжээгүй шалгадаг тул давхар илгээсэн (double submit) хүсэлтийг энд дахин шалгана.
        user = self.context["request"].user
        if ContestRegistration.objects.filter(contest=contest, user=user).exclude(status="cancelled").exists():
            raise serializers.ValidationError("Та энэ тэмцээнд бүртгүүлсэн байна.")
        # Хураамж = нэг гишүүний хураамж × гишүүдийн тоо. Бүртгүүлэх үед төлбөр шаардахгүй.
        registration = ContestRegistration.objects.create(
            contest=contest,
            user=user,
            fee_per_member=contest.fee,
            amount_due=contest.fee * len(members),
            **validated_data,
        )
        ContestMember.objects.bulk_create(
            ContestMember(registration=registration, position=i, **m) for i, m in enumerate(members)
        )
        if registration.amount_due == 0:
            registration.status = "paid"
            registration.paid_at = timezone.now()
            registration.save(update_fields=["status", "paid_at"])
        return registration


class TcgPlayerRegistrationSerializer(CosplayTeamRegistrationSerializer):
    """Карт тоглоомын (ганцаарчилсан) маягт: тоглогчийн нэр (`team_name`), имэйл, утас.

    Төлбөр, засвар, дээд тооны дүрэм багийн бүртгэлтэй нэг — нэг гишүүнтэй баг мэт хадгална.
    """

    duplicate_message = DUPLICATE_PLAYER_MESSAGE

    members = ContestMemberSerializer(many=True, read_only=True)
    member_count = serializers.IntegerField(read_only=True)

    def validate(self, attrs):
        player = {"name": attrs["team_name"], "character": "", "fandom": ""}
        return super().validate({**attrs, "member_count": 1, "members": [player]})


def shared_registration_data(reg) -> dict:
    """Хуваалцах холбоосоор (нэвтрэхгүйгээр) харах мэдээлэл.

    Багийн гишүүд, төлбөр, данс харагдана. Ахлагчийн холбоо барих мэдээлэл, файлын нэр, токен харагдахгүй.
    """
    data = FORM_SERIALIZERS[reg.contest.form_type](reg).data
    for key in ("id", "contact_email", "contact_phone", "share_token", "can_edit"):
        data.pop(key, None)
    m = data["materials"]
    data["materials"] = {"status": m["status"], "status_label": m["status_label"], "deadline": m["deadline"]}
    return data


# Маягтын төрөл → serializer. Шинэ тэмцээний маягт нэмэхэд энд бүртгэнэ.
FORM_SERIALIZERS = {
    FormType.COSPLAY_TEAM: CosplayTeamRegistrationSerializer,
    FormType.TCG_PLAYER: TcgPlayerRegistrationSerializer,
}


