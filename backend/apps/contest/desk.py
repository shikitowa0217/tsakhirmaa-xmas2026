"""Тэмцээн хариуцагчийн самбар (/xmas2026/desk).

Админ (`is_staff`) болон «Тэмцээн хариуцагч» (`is_contest_manager`) хандана. Зөвхөн тэмцээний бүртгэлийг
харж, ая/зохиолыг хянана — төлбөрийн гүйлгээ, хуулга, тасалбар зэрэг бусад мэдээлэл энд харагдахгүй.
"""

import io

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from rest_framework import permissions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.events.services import current_event

from . import notify
from .models import ContestMember, ContestRegistration, MaterialsStatus, PaymentStatus


def can_manage_contests(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active and (user.is_staff or user.is_contest_manager))


class IsContestManager(permissions.BasePermission):
    def has_permission(self, request, view):
        return can_manage_contests(request.user)


def review_materials(reg: ContestRegistration, decision, note) -> None:
    """Ая, зохиолыг баталгаажуулах эсвэл засуулахаар буцаах (админ болон самбарт ижил дүрэм)."""
    if decision not in (MaterialsStatus.APPROVED, MaterialsStatus.REJECTED):
        raise ValidationError({"status": "approved эсвэл rejected байна."})
    if reg.status == PaymentStatus.CANCELLED:
        raise ValidationError("Цуцлагдсан бүртгэлийн ая, зохиолыг хянах боломжгүй.")
    if not (reg.audio_file or reg.script_file):
        raise ValidationError("Илгээсэн файл алга.")
    note = (note or "").strip()
    if decision == MaterialsStatus.REJECTED and not note:
        raise ValidationError({"note": "Юуг засах шаардлагатайг бичнэ үү."})
    reg.materials_status = decision
    reg.materials_note = note
    with transaction.atomic():
        reg.save(update_fields=["materials_status", "materials_note"])
        if decision == MaterialsStatus.REJECTED:
            # Багийн имэйл, утас руу шалтгааныг илгээнэ (worker дараалалаар).
            notify.enqueue_rejected(reg)


def _registrations():
    return (
        ContestRegistration.objects.filter(contest__event=current_event())
        .exclude(status=PaymentStatus.CANCELLED)
        .select_related("contest")
        .prefetch_related("members", "payments")
        .order_by("created_at")
    )


class DeskMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContestMember
        fields = ["name", "character", "fandom"]


class DeskRegistrationSerializer(serializers.ModelSerializer):
    contest_name = serializers.CharField(source="contest.name", read_only=True)
    members = DeskMemberSerializer(many=True, read_only=True)
    performance_label = serializers.CharField(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    paid_amount = serializers.IntegerField(read_only=True)
    covered_members = serializers.IntegerField(read_only=True)
    materials_status_label = serializers.CharField(source="get_materials_status_display", read_only=True)
    has_audio = serializers.SerializerMethodField()
    has_script = serializers.SerializerMethodField()

    class Meta:
        model = ContestRegistration
        fields = [
            "id", "contest_name", "team_name", "member_count", "performance_label", "members",
            "contact_phone", "contact_email", "payment_code", "status", "status_label",
            "amount_due", "paid_amount", "covered_members",
            "materials_status", "materials_status_label", "materials_note", "materials_submitted_at",
            "has_audio", "has_script", "created_at",
        ]

    def get_has_audio(self, obj):
        return bool(obj.audio_file)

    def get_has_script(self, obj):
        return bool(obj.script_file)


class DeskRegistrationsView(APIView):
    """Бүх идэвхтэй бүртгэл (цуцлагдсаныг оруулахгүй) + товч тоон мэдээлэл."""

    permission_classes = [IsContestManager]

    def get(self, request):
        regs = list(_registrations())
        contests = {r.contest_id: r.contest for r in regs}
        max_teams = sum(c.max_teams or 0 for c in contests.values()) or None
        summary = {
            "teams": len(regs),
            "max_teams": max_teams,
            "members": sum(r.member_count for r in regs),
            "paid": sum(r.status == PaymentStatus.PAID for r in regs),
            "materials_none": sum(r.materials_status == MaterialsStatus.NONE for r in regs),
            "materials_review": sum(r.materials_status == MaterialsStatus.SUBMITTED for r in regs),
            "materials_approved": sum(r.materials_status == MaterialsStatus.APPROVED for r in regs),
            "materials_rejected": sum(r.materials_status == MaterialsStatus.REJECTED for r in regs),
        }
        return Response({"summary": summary, "results": DeskRegistrationSerializer(regs, many=True).data})


class DeskMaterialsReviewView(APIView):
    permission_classes = [IsContestManager]

    def post(self, request, pk):
        reg = get_object_or_404(_registrations(), pk=pk)
        review_materials(reg, request.data.get("status"), request.data.get("note"))
        return Response(DeskRegistrationSerializer(reg).data)


class DeskExportView(APIView):
    """Бүртгэлийг Excel-ээр: «Багууд» ба «Гишүүд» хоёр хуудастай."""

    permission_classes = [IsContestManager]

    def get(self, request):
        regs = list(_registrations())
        wb = Workbook()
        teams = wb.active
        teams.title = "Багууд"
        teams.append([
            "№", "Багийн нэр", "Тэмцээн", "Гишүүд", "Үзүүлбэр", "Утас", "Имэйл", "Багийн код",
            "Төлбөр", "Төлсөн (₮)", "Нийт дүн (₮)", "Ая, зохиол", "Тайлбар", "Бүртгүүлсэн",
        ])
        members = wb.create_sheet("Гишүүд")
        members.append(["№", "Багийн нэр", "Гишүүн", "Нэр", "Дүр", "Фэндом"])
        for i, r in enumerate(regs, 1):
            teams.append([
                i, r.team_name, r.contest.name, r.member_count, r.performance_label, r.contact_phone,
                r.contact_email, r.payment_code, r.get_status_display(), r.paid_amount, r.amount_due,
                r.get_materials_status_display(), r.materials_note,
                timezone.localtime(r.created_at).strftime("%Y-%m-%d %H:%M"),
            ])
            for j, m in enumerate(r.members.all(), 1):
                members.append([i, r.team_name, j, m.name, m.character, m.fandom])
        for ws in (teams, members):
            for cell in ws[1]:
                cell.font = Font(bold=True)
                cell.alignment = Alignment(vertical="center")
            ws.freeze_panes = "A2"
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(width + 2, 6), 40)
        buf = io.BytesIO()
        wb.save(buf)
        name = f"cosplay-burtgel-{timezone.localdate():%Y%m%d}.xlsx"
        res = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        res["Content-Disposition"] = f'attachment; filename="{name}"'
        return res

