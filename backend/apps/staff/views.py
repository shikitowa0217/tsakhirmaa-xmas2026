import csv
from datetime import timedelta

from django.conf import settings
from django.db.models import Case, Count, F, Q, Sum, Value, When
from django.db.models.functions import Coalesce, TruncDate
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.contest.desk import review_materials
from apps.contest.models import SEPARATE_SITE_SLUGS, Contest, ContestRegistration
from apps.events.models import FaqItem, ProgramItem
from apps.events.services import current_event
from apps.events.venue import VENUE
from apps.payments.models import (
    NON_EXPENSE_CATEGORIES, BankStatement, BankTransaction, Expense, ExpenseCategory, IncomeCategory, Payment,
    QPayTransaction,
    Refund, TxnStatus,
)
from apps.payments.services import (
    EXCLUDED_INCOME, QPAY_INCOME, auto_match, categorize_income, create_refund, find_target, import_statement, manual_match,
    pending_refund_for, preview_refund, preview_unpay, reassign_payment, restore_registration,
)
from apps.payments.statement_parser import StatementError, parse_statement
from apps.tickets.models import OrderStatus, PromoCode, Ticket, TicketOrder, TicketType
from apps.tickets.services import cancel_order, create_gift_order, reactivate_order

from . import serializers as s


def ticket_type_counts():
    """Тасалбарын төрлийн тоо: захиалсан (pending+төлсөн), төлсөн, үүдэнд ашигласан.

    reserved/paid/gift/used — тасалбарын ширхэгээр (хязгаартай харьцуулна); *_people — нэвтрэх хүний тоогоор.
    """
    paid = Q(orders__status=OrderStatus.PAID)
    used = Q(orders__ticket__status=Ticket.Status.USED)
    return {
        "reserved": Coalesce(Sum("orders__quantity", filter=~Q(orders__status=OrderStatus.CANCELLED)), 0),
        "paid": Coalesce(Sum("orders__quantity", filter=paid), 0),
        # "paid"-д багтана; үүнээс хэд нь үнэгүй олгосон.
        "gift": Coalesce(Sum("orders__quantity", filter=paid & Q(orders__is_gift=True)), 0),
        "used": Coalesce(Sum("orders__quantity", filter=used), 0),
        "paid_people": Coalesce(Sum(F("orders__quantity") * F("orders__people_per_ticket"), filter=paid), 0),
        "used_people": Coalesce(Sum("orders__ticket__quantity", filter=used), 0),
    }


class IsStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class Pagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 500


class StaffMixin:
    permission_classes = [IsStaff]
    pagination_class = Pagination


def _search(qs, request, *fields):
    q = (request.query_params.get("q") or "").strip()
    if not q:
        return qs
    cond = Q()
    for f in fields:
        cond |= Q(**{f"{f}__icontains": q})
    return qs.filter(cond).distinct()


def _filter(qs, request, *params):
    for p in params:
        v = request.query_params.get(p)
        if v:
            qs = qs.filter(**{p: v})
    return qs


# ---------- Dashboard ----------

class DashboardView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        event = current_event()

        ticket_types = TicketType.objects.filter(event=event).annotate(
            **ticket_type_counts(),
        )
        tickets = [
            {"id": t.id, "name": t.name, "price": t.price, "limit": t.sales_limit,
             "reserved": t.reserved, "paid": t.paid, "used": t.used,
             "people_per_ticket": t.people_per_ticket, "paid_people": t.paid_people, "used_people": t.used_people}
            for t in ticket_types
        ]

        contests = [
            {"id": c.id, "name": c.name, "fee": c.fee, "has_registration": c.has_registration,
             "open": c.is_accepting,
             "registered": c.registered, "paid": c.paid, "pending": c.pending}
            for c in Contest.objects.filter(event=event).annotate(
                registered=Count("registrations", filter=~Q(registrations__status="cancelled")),
                paid=Count("registrations", filter=Q(registrations__status="paid")),
                pending=Count("registrations", filter=Q(registrations__status="pending")),
            )
        ]

        # Буцаасан мөнгийг орлогоос хасна (буцаалтын зарлага зардалд тооцогдохгүй).
        revenue = {k: _net_income(k)["total"] for k in Payment.Kind.values}
        revenue["qpay_surcharge"] = _qpay_surcharge()["total"]
        expenses_qs = Expense.objects.exclude(category__in=NON_EXPENSE_CATEGORIES)
        expense_total = int(expenses_qs.aggregate(s=Sum("transaction__amount"))["s"] or 0) + _withheld_fees()["total"]

        # Сүүлийн 30 хоногийн баталгаажсан орлого (гүйлгээний огноогоор).
        # TruncDate TIME_ZONE-оор өдөрлөдөг тул эхлэх өдрийг ч UTC биш, орон нутгийн огнооноос тооцно.
        since = timezone.localdate() - timedelta(days=29)
        rows = (
            Payment.objects.annotate(paid_on=TruncDate(Coalesce("transaction__posted_at", "qpay_transaction__paid_at")))
            .filter(paid_on__gte=since).annotate(day=F("paid_on"))
            .values("day", "kind")
            .annotate(total=Sum("amount"))
        )
        by_day = {}
        for r in rows:
            by_day.setdefault(r["day"], {})[r["kind"]] = int(r["total"])
        series = []
        for i in range(30):
            d = since + timedelta(days=i)
            day = by_day.get(d, {})
            series.append({"date": d.isoformat(), "ticket": day.get("ticket", 0), "contest": day.get("contest", 0)})

        return Response({
            "event": {"name": event.name, "date": event.date, "venue": VENUE,
                      "days_left": (event.date - timezone.localdate()).days},
            "tickets": tickets,
            "tickets_total": {
                "limit": sum(t["limit"] for t in tickets),
                "reserved": sum(t["reserved"] for t in tickets),
                "paid": sum(t["paid"] for t in tickets),
                "used": sum(t["used"] for t in tickets),
                "paid_people": sum(t["paid_people"] for t in tickets),
                "used_people": sum(t["used_people"] for t in tickets),
            },
            "orders_pending": TicketOrder.objects.filter(status=OrderStatus.PENDING).count(),
            "contests": contests,
            "revenue": {**revenue, "total": sum(revenue.values())},
            "expenses": {
                "total": expense_total,
                "uncategorized": Expense.objects.filter(category=ExpenseCategory.UNCATEGORIZED).count(),
            },
            "bank": {
                "unmatched": BankTransaction.objects.filter(status=TxnStatus.UNMATCHED).count(),
                "review": BankTransaction.objects.filter(status=TxnStatus.REVIEW).count(),
                "qpay_review": QPayTransaction.objects.filter(needs_review=True).count(),
                "last_import": BankStatement.objects.values_list("imported_at", flat=True).first(),
            },
            "series": series,
        })


# ---------- Арга хэмжээ, хөтөлбөр ----------

class EventView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        return Response(s.EventSerializer(current_event()).data)

    def patch(self, request):
        ser = s.EventSerializer(current_event(), data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data)


class ProgramViewSet(StaffMixin, viewsets.ModelViewSet):
    serializer_class = s.ProgramItemSerializer
    pagination_class = None

    def get_queryset(self):
        return ProgramItem.objects.filter(event=current_event())

    def perform_create(self, serializer):
        serializer.save(event=current_event())


class FaqViewSet(StaffMixin, viewsets.ModelViewSet):
    serializer_class = s.FaqItemSerializer
    pagination_class = None

    def get_queryset(self):
        return FaqItem.objects.filter(event=current_event())

    def perform_create(self, serializer):
        serializer.save(event=current_event())


# ---------- Тэмцээн ----------

class ContestViewSet(StaffMixin, viewsets.ModelViewSet):
    serializer_class = s.ContestSerializer
    pagination_class = None
    http_method_names = ["get", "post", "patch"]

    def get_queryset(self):
        # Тусдаа сайттай тэмцээн (OPTCG) бүртгэлээ харуулахын тулд жагсаалтад орно, засагдахгүй.
        return Contest.objects.filter(event=current_event()).annotate(
            registered=Count("registrations", filter=~Q(registrations__status="cancelled")),
            paid=Count("registrations", filter=Q(registrations__status="paid")),
        )

    def perform_create(self, serializer):
        serializer.save(event=current_event())

    def perform_update(self, serializer):
        if serializer.instance.slug in SEPARATE_SITE_SLUGS:
            raise ValidationError(f"Энэ тэмцээний тохиргоог /{serializer.instance.slug}/admin хуудаснаас засна.")
        serializer.save()


class RegistrationViewSet(StaffMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = s.RegistrationSerializer

    def get_queryset(self):
        # OPTCG-ийн бүртгэл ч энд харагдана (/desk-д харагдахгүй).
        qs = ContestRegistration.objects.select_related("contest", "user").prefetch_related(
            "members", "payments__transaction", "payments__qpay_transaction__invoice", "refunds", "files"
        ).annotate(
            cancelled_last=Case(When(status="cancelled", then=Value(1)), default=Value(0)),
        ).order_by("cancelled_last", "-created_at", "-id")  # цуцлагдсан нь хамгийн доор, бусад нь шинээс хуучин руу
        qs = _filter(qs, self.request, "contest", "status", "member_count", "materials_status")
        return _search(qs, self.request, "team_name", "payment_code", "contact_phone", "contact_email", "members__name")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        reg = self.get_object()
        if reg.status == "paid":
            raise ValidationError("Төлбөр нь баталгаажсан бүртгэлийг цуцлах боломжгүй.")
        reg.status = "cancelled"
        reg.save(update_fields=["status"])
        return Response(self.get_serializer(reg).data)

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        """Цуцлагдсан бүртгэлийг сэргээнэ (орсон төлбөрөөр дахин тооцно)."""
        try:
            reg = restore_registration(self.get_object(), user=request.user)
        except ValueError as e:
            raise ValidationError(str(e))
        return Response(self.get_serializer(self.get_queryset().get(pk=reg.pk)).data)

    @action(detail=True, methods=["post"], url_path="materials-review")
    def materials_review(self, request, pk=None):
        """Материалыг баталгаажуулах эсвэл засуулахаар буцаах."""
        reg = self.get_object()
        if not reg.contest.material_slots:
            raise ValidationError("Энэ тэмцээн материал авдаггүй.")
        review_materials(reg, request.data.get("status"), request.data.get("note"))
        return Response(self.get_serializer(reg).data)


# ---------- Тасалбар ----------

class TicketTypeViewSet(StaffMixin, viewsets.ModelViewSet):
    serializer_class = s.TicketTypeSerializer
    pagination_class = None
    http_method_names = ["get", "post", "patch"]

    def get_queryset(self):
        return TicketType.objects.filter(event=current_event()).annotate(
            **ticket_type_counts(),
        )

    def perform_create(self, serializer):
        serializer.save(event=current_event())


class PromoCodeViewSet(StaffMixin, viewsets.ModelViewSet):
    """Тасалбарын промо код. Ашиглагдсан кодыг устгахгүй — идэвхгүй болгоно."""

    serializer_class = s.PromoCodeSerializer
    pagination_class = None
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        active = ~Q(orders__status=OrderStatus.CANCELLED)
        paid = Q(orders__status=OrderStatus.PAID)
        return PromoCode.objects.filter(event=current_event()).annotate(
            used=Count("orders", filter=active),
            paid=Count("orders", filter=paid),
            discount_total=Coalesce(Sum("orders__discount_amount", filter=paid), 0),
        )

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "event": current_event()}

    def perform_create(self, serializer):
        serializer.save(event=current_event())

    def perform_destroy(self, instance):
        if instance.orders.exists():
            raise ValidationError("Энэ кодоор захиалга хийгдсэн тул устгах боломжгүй. Идэвхгүй болгоно уу.")
        instance.delete()


class TicketOrderViewSet(StaffMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = s.TicketOrderSerializer

    def get_queryset(self):
        # Хугацаа дууссан захиалгыг worker (run_worker, минут тутам) цуцална — уншихад өгөгдөл өөрчлөхгүй.
        qs = TicketOrder.objects.select_related("ticket_type", "user", "ticket", "promo_code").prefetch_related("payments__transaction", "payments__qpay_transaction__invoice", "refunds")
        qs = _filter(qs, self.request, "status", "ticket_type", "promo_code")
        # Цуцлагдсан захиалгыг жагсаалтад харуулахгүй (үйлдлүүд get_object-оор хандсаар байна).
        if self.action == "list":
            qs = qs.exclude(status=OrderStatus.CANCELLED)
        if self.request.query_params.get("gift") in ("1", "true"):
            qs = qs.filter(is_gift=True)
        return _search(qs, self.request, "payment_code", "ticket__number", "full_name", "phone", "email")

    @action(detail=False, methods=["get"], url_path="gift-recipient")
    def gift_recipient(self, request):
        """Үнэгүй тасалбар олгохоос өмнө хэрэглэгчийг имэйл/утсаар шалгана."""
        user = s.find_user(request.query_params.get("q", ""))
        if user is None:
            raise ValidationError({"user": "Ийм имэйл эсвэл утастай бүртгэлтэй хэрэглэгч олдсонгүй."})
        return Response(s.GiftRecipientSerializer(user).data)

    @action(detail=False, methods=["post"])
    def gift(self, request):
        """Үнэгүй тасалбар олгоно — шууд тасалбар үүсч QR имэйл илгээгдэнэ."""
        ser = s.GiftTicketSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if d["ticket_type"].event_id != current_event().id:
            raise ValidationError({"ticket_type": "Энэ арга хэмжээний тасалбар биш."})
        order = create_gift_order(
            ticket_type=d["ticket_type"], quantity=d["quantity"], user=d["user"], note=d["note"],
            issued_by=request.user,
        )
        order = self.get_queryset().get(pk=order.pk)
        return Response(self.get_serializer(order).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = self.get_object()
        if order.status == OrderStatus.PAID and not order.is_gift:
            raise ValidationError("Төлбөр нь баталгаажсан захиалгыг цуцлах боломжгүй.")
        if hasattr(order, "ticket") and order.ticket.status == Ticket.Status.USED:
            raise ValidationError("Үүдэнд ашигласан тасалбарыг цуцлах боломжгүй.")
        cancel_order(order)
        return Response(self.get_serializer(self.get_queryset().get(pk=order.pk)).data)

    @action(detail=True, methods=["post"], url_path="resend-email")
    def resend_email(self, request, pk=None):
        from apps.tickets.emails import send_ticket_email

        order = self.get_object()
        if order.status != OrderStatus.PAID:
            raise ValidationError("Зөвхөн төлбөр баталгаажсан захиалгын тасалбарыг илгээнэ.")
        if not send_ticket_email(order.pk):
            raise ValidationError("Имэйл илгээж чадсангүй. SMTP тохиргоог шалгана уу.")
        order.refresh_from_db()
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        order = self.get_object()
        reactivate_order(order)
        return Response(self.get_serializer(self.get_queryset().get(pk=order.pk)).data)


# ---------- Төлбөр, хуулга ----------

class StatementViewSet(StaffMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = s.StatementSerializer
    queryset = BankStatement.objects.select_related("imported_by")
    parser_classes = [MultiPartParser]

    def create(self, request):
        f = request.FILES.get("file")
        if f is None or not f.name.lower().endswith(".xlsx"):
            raise ValidationError({"file": "Банкны .xlsx хуулга оруулна уу."})
        try:
            parsed = parse_statement(f.read(), expected_account=settings.PAYMENT_ACCOUNT_NUMBER)
            result = import_statement(parsed, file_name=f.name, user=request.user)
        except StatementError as e:
            raise ValidationError({"file": e.errors})
        return Response(
            {
                "statement": s.StatementSerializer(result.statement).data,
                "new": result.new, "duplicates": result.duplicates, "matched": result.matched,
                "review": result.review, "unmatched": result.unmatched, "expenses": result.expenses,
                "warnings": result.warnings,
            },
            status=status.HTTP_201_CREATED,
        )


# Админы оролцоогүйгээр ангилагдсан мөрүүд.
AUTO_STATUSES = [TxnStatus.MATCHED, TxnStatus.QPAY]
QPAY_SURCHARGE = "qpay_surcharge"


class TransactionViewSet(StaffMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = s.TransactionSerializer

    def get_queryset(self):
        qs = BankTransaction.objects.select_related(
            "payment__ticket_order__ticket_type", "payment__contest_registration", "expense",
            "refund__ticket_order__ticket_type", "refund__contest_registration",
        )
        qs = _filter(qs, self.request, "status")
        params = self.request.query_params
        # Зарлагын ангилал. Банкны шимтгэлд QPay-ийн суутгалтай орлогын мөрүүд ч багтана.
        category = params.get("category")
        if category == ExpenseCategory.BANK_FEE:
            qs = qs.filter(Q(expense__category=category) | Q(status=TxnStatus.QPAY, withheld_fee__gt=0))
        elif category:
            qs = qs.filter(direction="out", expense__category=category)
        else:
            qs = _filter(qs, self.request, "direction")
        # auto: кодоор тасалбар/тэмцээнд бүртгэгдсэн болон QPay-ийн мөр, rest: үлдсэн бүх гүйлгээ
        group = params.get("group")
        if group == "auto":
            qs = qs.filter(status__in=AUTO_STATUSES)
        elif group == "rest":
            qs = qs.exclude(status__in=AUTO_STATUSES)
        # Орлогын төрөл: ticket / contest / бусад орлогын ангилал / unclassified / excluded / qpay
        kind = params.get("kind")
        if kind in Payment.Kind.values:
            qs = qs.filter(payment__kind=kind)
        elif kind in IncomeCategory.values:
            qs = qs.filter(status=TxnStatus.OTHER_INCOME, income_category=kind)
        elif kind == "unclassified":
            qs = qs.filter(direction="in", status__in=[TxnStatus.UNMATCHED, TxnStatus.REVIEW])
        elif kind == EXCLUDED_INCOME:
            qs = qs.filter(status=TxnStatus.IGNORED)
        elif kind in (QPAY_INCOME, QPAY_SURCHARGE):
            qs = qs.filter(status=TxnStatus.QPAY)
        return _search(qs, self.request, "description", "counterparty")

    def _income(self):
        txn = self.get_object()
        if txn.direction != "in" or hasattr(txn, "payment"):
            raise ValidationError("Зөвхөн төлбөрт холбогдоогүй орлогын гүйлгээнд хамаарна.")
        return txn

    @action(detail=True, methods=["post"])
    def match(self, request, pk=None):
        txn = self._income()
        try:
            manual_match(txn, request.data.get("code", ""), request.user)
        except ValueError as e:
            raise ValidationError({"code": str(e)})
        return Response(self.get_serializer(self.get_queryset().get(pk=txn.pk)).data)

    @action(detail=True, methods=["post"])
    def ignore(self, request, pk=None):
        txn = self._income()
        categorize_income(txn, EXCLUDED_INCOME)
        return Response(self.get_serializer(txn).data)

    @action(detail=True, methods=["post"])
    def categorize(self, request, pk=None):
        """Тасалбар/тэмцээний бус орлогыг ангилна (хоосон бол ангиллыг арилгаж дахин тааруулна)."""
        txn = self._income()
        try:
            categorize_income(txn, request.data.get("category", ""))
        except ValueError as e:
            raise ValidationError({"category": str(e)})
        return Response(self.get_serializer(self.get_queryset().get(pk=txn.pk)).data)

    @action(detail=True, methods=["post"])
    def reassign(self, request, pk=None):
        """Андуурч өөр код руу тулгагдсан төлбөрийг зөв захиалга/бүртгэл рүү шилжүүлнэ."""
        txn = self.get_object()
        payment = getattr(txn, "payment", None)
        if payment is None:
            raise ValidationError({"code": "Энэ гүйлгээ төлбөрт холбогдоогүй байна."})
        try:
            reassign_payment(payment, request.data.get("code", ""), user=request.user, note=request.data.get("note", ""))
        except ValueError as e:
            raise ValidationError({"code": str(e)})
        return Response(self.get_serializer(self.get_queryset().get(pk=txn.pk)).data)

    @action(detail=True, methods=["post"])
    def refund(self, request, pk=None):
        """Банкны зарлагын гүйлгээг буцаалт гэж бүртгэнэ (хүлээгдэж буй ижил буцаалт байвал түүнтэй нийлүүлнэ)."""
        txn = self.get_object()
        try:
            create_refund(request.data.get("code", ""), reason=request.data.get("reason", ""), user=request.user, txn=txn)
        except ValueError as e:
            raise ValidationError({"code": str(e)})
        return Response(self.get_serializer(self.get_queryset().get(pk=txn.pk)).data)

    @action(detail=True, methods=["post"])
    def rematch(self, request, pk=None):
        txn = self._income()
        auto_match(txn)
        return Response(self.get_serializer(self.get_queryset().get(pk=txn.pk)).data)

    @action(detail=False, url_path="income-categories")
    def income_categories(self, request):
        return Response([{"value": v, "label": l} for v, l in IncomeCategory.choices])


# ---------- Санхүүгийн тойм ----------

class RefundViewSet(StaffMixin, mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """Буцаалт: жагсаалт (?pending=1 — зарлагатай нийлээгүй), урьдчилан бүртгэх, цуцлагдах эсэхийг урьдчилан харах."""

    serializer_class = s.RefundSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Refund.objects.select_related(
            "ticket_order__ticket_type", "contest_registration", "transaction", "created_by"
        )
        if self.request.query_params.get("pending") in ("1", "true"):
            qs = qs.filter(transaction__isnull=True)
        return qs

    def create(self, request):
        try:
            refund = create_refund(
                request.data.get("code", ""), amount=request.data.get("amount"),
                reason=request.data.get("reason", ""), user=request.user,
            )
        except ValueError as e:
            raise ValidationError({"detail": str(e)})
        return Response(self.get_serializer(self.get_queryset().get(pk=refund.pk)).data, status=status.HTTP_201_CREATED)

    @action(detail=False)
    def preview(self, request):
        """Админ батлахаас өмнө: орсон цэвэр дүн, энэ буцаалтын дараа захиалга/бүртгэл цуцлагдах эсэх."""
        from decimal import Decimal, InvalidOperation

        from django.db import transaction as db_transaction

        with db_transaction.atomic():
            target = find_target((request.query_params.get("code") or "").strip().upper())
        if target is None:
            raise ValidationError({"code": "Код бүхий захиалга, бүртгэл олдсонгүй."})
        try:
            amount = Decimal(request.query_params.get("amount") or "0")
        except InvalidOperation:
            amount = Decimal(0)
        # link=1: банкны зарлагын мөрөөс — урьдчилан бүртгэсэн ижил дүнтэй буцаалт байвал түүнтэй нийлнэ (төлөв өөрчлөгдөхгүй).
        with db_transaction.atomic():
            links = request.query_params.get("link") in ("1", "true") and amount > 0 and pending_refund_for(target, amount) is not None
        return Response({
            "code": target.payment_code, "status": target.status, "paid_amount": target.paid_amount,
            "amount_due": target.amount_due, "links_pending": links,
            "will_cancel": not links and amount > 0 and preview_refund(target, amount),
            "will_unpay": not links and amount > 0 and preview_unpay(target, amount),
        })


def _net_income(kind: str) -> dict:
    """Тасалбар/тэмцээний орлого: орсон төлбөрөөс буцаалтыг хассан цэвэр дүн."""
    paid = Payment.objects.filter(kind=kind).aggregate(total=Sum("amount"), count=Count("id"))
    refunded = int(Refund.objects.filter(kind=kind).aggregate(s=Sum("amount"))["s"] or 0)
    gross = int(paid["total"] or 0)
    return {"total": gross - refunded, "gross": gross, "refunded": refunded, "count": paid["count"]}


def _qpay_surcharge() -> dict:
    """Хэрэглэгчийн QPay-ээр төлөхдөө үнэ, хураамж дээр нэмж төлсөн дүн — тасалбар, тэмцээний орлогоос тусдаа."""
    totals = QPayTransaction.objects.filter(payment__isnull=False, surcharge__gt=0).aggregate(
        total=Sum("surcharge"), count=Count("id"),
    )
    return {"total": int(totals["total"] or 0), "count": totals["count"]}


def _qpay_deposits():
    return BankTransaction.objects.filter(status=TxnStatus.QPAY)


def _withheld_fees() -> dict:
    """QPay-ийн суутгал: дансанд ороогүй тул хуулгад зарлагын мөр болж гардаггүй ч зардал мөн."""
    totals = _qpay_deposits().filter(withheld_fee__gt=0).aggregate(total=Sum("withheld_fee"), count=Count("id"))
    return {"total": int(totals["total"] or 0), "count": totals["count"]}


class FinanceView(APIView):
    """Орлого (тасалбар, тэмцээн, бусад ангилал), зарлага (ангиллаар), ангилаагүй гүйлгээний тоо."""

    permission_classes = [IsStaff]

    def get(self, request):
        def agg(qs, field="amount"):
            r = qs.aggregate(total=Sum(field), count=Count("id"))
            return {"total": int(r["total"] or 0), "count": r["count"]}

        txns = BankTransaction.objects
        income = [
            {"key": k, "label": label, **_net_income(k)}
            for k, label in (("ticket", "Тасалбар"), ("contest", "Тэмцээний бүртгэл"))
        ]
        surcharge = _qpay_surcharge()
        if surcharge["count"]:
            income.append({"key": QPAY_SURCHARGE, "label": "QPay нэмэгдэл (хэрэглэгч төлсөн)", **surcharge})
        other = {
            r["income_category"]: r
            for r in txns.filter(status=TxnStatus.OTHER_INCOME)
            .values("income_category").annotate(total=Sum("amount"), count=Count("id"))
        }
        income += [
            {"key": v, "label": label, "total": int((other.get(v) or {}).get("total") or 0),
             "count": (other.get(v) or {}).get("count", 0)}
            for v, label in IncomeCategory.choices
        ]
        exp_labels = dict(ExpenseCategory.choices)
        expense = [
            {"key": r["category"], "label": exp_labels[r["category"]], "total": int(r["total"] or 0), "count": r["count"]}
            for r in Expense.objects.exclude(category__in=NON_EXPENSE_CATEGORIES).values("category")
            .annotate(total=Sum("transaction__amount"), count=Count("id")).order_by("-total")
        ]
        withheld = _withheld_fees()
        if withheld["count"]:
            bank_fee = next((e for e in expense if e["key"] == ExpenseCategory.BANK_FEE), None)
            if bank_fee is None:
                bank_fee = {"key": ExpenseCategory.BANK_FEE, "label": exp_labels[ExpenseCategory.BANK_FEE], "total": 0, "count": 0}
                expense.append(bank_fee)
            bank_fee["total"] += withheld["total"]
            bank_fee["count"] += withheld["count"]
        income_total = sum(i["total"] for i in income)
        expense_total = sum(e["total"] for e in expense)
        return Response({
            "income": income,
            "income_total": income_total,
            "unclassified": agg(txns.filter(direction="in", status__in=[TxnStatus.UNMATCHED, TxnStatus.REVIEW])),
            "excluded": agg(txns.filter(status=TxnStatus.IGNORED)),
            # Нийт дүн = дансанд орсон + суутгасан шимтгэл.
            "qpay_deposits": agg(_qpay_deposits(), F("amount") + F("withheld_fee")),
            "expense": expense,
            "expense_total": expense_total,
            "expense_uncategorized": Expense.objects.filter(category=ExpenseCategory.UNCATEGORIZED).count(),
            "refunds": {
                **agg(Refund.objects.all()),
                "pending": agg(Refund.objects.filter(transaction__isnull=True)),
            },
            "net": income_total - expense_total,
            "groups": {
                "auto": txns.filter(status__in=AUTO_STATUSES).count(),
                "rest": txns.exclude(status__in=AUTO_STATUSES).count(),
            },
        })


# ---------- Зарлага ----------

class ExpenseViewSet(StaffMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = s.ExpenseSerializer
    http_method_names = ["get", "patch"]

    def get_queryset(self):
        qs = Expense.objects.select_related("transaction")
        qs = _filter(qs, self.request, "category")
        return _search(qs, self.request, "purpose", "note", "transaction__description", "transaction__counterparty")

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)

    @action(detail=False)
    def categories(self, request):
        # «Буцаалт» ангиллыг зөвхөн буцаалт бүртгэхэд автоматаар тавина.
        return Response([{"value": v, "label": l} for v, l in ExpenseCategory.choices if v != ExpenseCategory.REFUND])

    @action(detail=False)
    def summary(self, request):
        rows = (
            Expense.objects.values("category").annotate(total=Sum("transaction__amount"), count=Count("id"))
            .order_by("-total")
        )
        labels = dict(ExpenseCategory.choices)
        return Response([
            {"category": r["category"], "label": labels[r["category"]], "total": int(r["total"] or 0), "count": r["count"]}
            for r in rows
        ])

    @action(detail=False)
    def export(self, request):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="zarlaga.csv"'
        response.write("﻿")
        w = csv.writer(response)
        w.writerow(["Огноо", "Дүн", "Ангилал", "Зориулалт", "Харьцсан данс", "Гүйлгээний утга", "Тэмдэглэл"])
        for e in self.get_queryset():
            t = e.transaction
            w.writerow([f"{timezone.localtime(t.posted_at):%Y-%m-%d %H:%M}", t.amount, e.get_category_display(),
                        e.purpose, t.counterparty, t.description, e.note])
        if request.query_params.get("category") in (None, "", ExpenseCategory.BANK_FEE):
            for t in _qpay_deposits().filter(withheld_fee__gt=0):
                w.writerow([f"{timezone.localtime(t.posted_at):%Y-%m-%d %H:%M}", t.withheld_fee,
                            ExpenseCategory.BANK_FEE.label, "QPay суутгал", t.counterparty, t.description, ""])
        return response
