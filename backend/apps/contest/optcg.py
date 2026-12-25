"""One Piece TCG тэмцээний тусдаа сайтын (repo-ийн optcg/, хаяг нь /optcg) API: /xmas2026/api/optcg/.

Хэрэглэгч, нэвтрэлт, төлбөр, бааз нь xmas2026-тай нэг: бүртгэл нь ContestRegistration (C-код) тул банкны
хуулга импортлоход төлбөр нь автоматаар холбогдоно. xmas2026-ийн сайт, админд энэ тэмцээн харагдахгүй.
"""

from django.shortcuts import get_object_or_404
from django.urls import path
from rest_framework import permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.events.services import current_event
from apps.payments.qpay_services import is_payable

from .desk import IsContestManager
from .models import OPTCG_SLUG, Contest, ContestRegistration
from .serializers import TcgPlayerRegistrationSerializer

SETTINGS_FIELDS = ("fee", "registration_open", "registration_deadline", "max_teams", "rules", "rules_en")


def _contest() -> Contest:
    return get_object_or_404(Contest, event=current_event(), slug=OPTCG_SLUG)


def _registrations():
    return (
        ContestRegistration.objects.filter(contest__slug=OPTCG_SLUG, contest__event=current_event())
        .select_related("contest").prefetch_related("members", "payments", "refunds", "files")
    )


class InfoView(APIView):
    """Тэмцээний нийтийн мэдээлэл."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        c = _contest()
        event = c.event
        return Response({
            "name": c.name,
            "name_en": c.name_en,
            "fee": c.fee,
            "registration_deadline": c.registration_deadline,
            "max_players": c.max_teams,
            "registered": c.active_teams,
            "is_full": c.is_full,
            "is_accepting": c.is_accepting,
            "rules": c.effective_rules,
            "rules_en": c.effective_rules_en,
            # Зарлаагүй огноог ил гаргахгүй. Газар нь сайтын кодонд тогтмол (optcg/src/components/Site.tsx).
            "date": None if event.date_tba else event.date,
            "start_time": None if event.date_tba else event.start_time,
        })


class MyRegistrationView(APIView):
    """Нэвтэрсэн хэрэглэгчийн бүртгэл: харах, бүртгүүлэх (POST), мэдээллээ засах (PUT)."""

    permission_classes = [permissions.IsAuthenticated]

    def _active(self):
        return _registrations().filter(user=self.request.user).exclude(status="cancelled").first()

    def _data(self, reg):
        data = dict(TcgPlayerRegistrationSerializer(reg).data)
        # Багийн бүртгэлийн талбарууд энэ сайтад хэрэггүй.
        for key in ("members", "member_count", "covered_members", "performance_seconds", "performance_label",
                    "materials", "share_token", "fee_per_member", "form_type"):
            data.pop(key, None)
        return {**data, "qpay": is_payable(reg)}

    def get(self, request):
        reg = self._active()
        return Response({
            "registration": self._data(reg) if reg else None,
            "cancelled": not reg and _registrations().filter(user=request.user, status="cancelled").exists(),
        })

    def post(self, request):
        serializer = TcgPlayerRegistrationSerializer(
            data=request.data, context={"request": request, "contest": _contest()})
        serializer.is_valid(raise_exception=True)
        return Response(self._data(serializer.save()), status=201)

    def put(self, request):
        reg = self._active()
        if reg is None:
            raise ValidationError("Та энэ тэмцээнд бүртгүүлээгүй байна.")
        serializer = TcgPlayerRegistrationSerializer(reg, data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(self._data(serializer.save()))


class IsStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class AdminView(APIView):
    """Зохион байгуулагчийн самбар: тоглогчдыг админ, тэмцээн хариуцагч харна; тохиргоог зөвхөн админ өөрчилнө."""

    def get_permissions(self):
        return [IsContestManager() if self.request.method == "GET" else IsStaff()]

    def _settings(self, contest):
        data = {f: getattr(contest, f) for f in SETTINGS_FIELDS}
        return {**data, "rules": contest.effective_rules, "rules_en": contest.effective_rules_en}

    def get(self, request):
        regs = _registrations().order_by("created_at")
        return Response({
            "settings": self._settings(_contest()),
            "can_edit": request.user.is_staff,
            "players": [
                {
                    "id": r.id, "name": r.team_name, "phone": r.contact_phone, "email": r.contact_email,
                    "payment_code": r.payment_code, "status": r.status, "status_label": r.get_status_display(),
                    "paid_amount": r.paid_amount, "amount_due": r.amount_due, "created_at": r.created_at,
                }
                # Цуцлагдсан нь хамгийн доор, бусад нь бүртгүүлсэн дарааллаар.
                for r in sorted(regs, key=lambda r: r.status == "cancelled")
            ],
        })

    def patch(self, request):
        from apps.staff.serializers import ContestSerializer  # staff нь contest-ийг импортолдог

        unknown = set(request.data) - set(SETTINGS_FIELDS)
        if unknown:
            raise ValidationError(f"Танигдаагүй талбар: {', '.join(sorted(unknown))}")
        contest = _contest()
        serializer = ContestSerializer(contest, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(self._settings(serializer.save()))


class AdminCancelView(APIView):
    permission_classes = [IsStaff]

    def post(self, request, pk):
        reg = get_object_or_404(_registrations(), pk=pk)
        if reg.status == "paid":
            raise ValidationError("Төлбөр нь баталгаажсан бүртгэлийг цуцлах боломжгүй.")
        reg.status = "cancelled"
        reg.save(update_fields=["status"])
        return Response(status=204)


class AdminRestoreView(APIView):
    permission_classes = [IsStaff]

    def post(self, request, pk):
        from apps.payments.services import restore_registration  # payments нь contest-ийг импортолдог

        reg = get_object_or_404(_registrations(), pk=pk)
        try:
            restore_registration(reg, user=request.user)
        except ValueError as e:
            raise ValidationError(str(e))
        return Response(status=204)


urlpatterns = [
    path("", InfoView.as_view()),
    path("registration/", MyRegistrationView.as_view()),
    path("admin/", AdminView.as_view()),
    path("admin/registrations/<int:pk>/cancel/", AdminCancelView.as_view()),
    path("admin/registrations/<int:pk>/restore/", AdminRestoreView.as_view()),
]
