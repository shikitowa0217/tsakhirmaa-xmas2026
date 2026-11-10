import csv
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q, Sum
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

from apps.contest.models import Contest, ContestRegistration, MaterialsStatus
from apps.events.models import FaqItem, ProgramItem
from apps.events.services import current_event
from apps.payments.models import BankStatement, BankTransaction, Expense, ExpenseCategory, Payment, TxnStatus
from apps.payments.services import auto_match, import_statement, manual_match
from apps.payments.statement_parser import StatementError, parse_statement
from apps.tickets.models import OrderStatus, Ticket, TicketOrder, TicketType
from apps.tickets.services import cancel_order, create_gift_order, delete_expired_orders, reactivate_order

from . import serializers as s


def ticket_type_counts():
    """Тасалбарын төрлийн тоо: захиалсан (pending+төлсөн), төлсөн, үүдэнд ашигласан — хүний тоогоор."""
    return {
        "reserved": Coalesce(Sum("orders__quantity", filter=~Q(orders__status=OrderStatus.CANCELLED)), 0),
        "paid": Coalesce(Sum("orders__quantity", filter=Q(orders__status=OrderStatus.PAID)), 0),
        # "paid"-д багтана; үүнээс хэд нь үнэгүй олгосон.
        "gift": Coalesce(Sum("orders__quantity", filter=Q(orders__status=OrderStatus.PAID, orders__is_gift=True)), 0),
        "used": Coalesce(Sum("orders__ticket__quantity", filter=Q(orders__ticket__status=Ticket.Status.USED)), 0),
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
        now = timezone.now()

        ticket_types = TicketType.objects.filter(event=event).annotate(
            **ticket_type_counts(),
        )
        tickets = [
            {"id": t.id, "name": t.name, "price": t.price, "limit": t.sales_limit,
             "reserved": t.reserved, "paid": t.paid, "used": t.used}
            for t in ticket_types
        ]

        contests = [
            {"id": c.id, "name": c.name, "fee": c.fee, "open": c.is_accepting,
             "registered": c.registered, "paid": c.paid, "pending": c.pending}
            for c in Contest.objects.filter(event=event).annotate(
                registered=Count("registrations", filter=~Q(registrations__status="cancelled")),
                paid=Count("registrations", filter=Q(registrations__status="paid")),
                pending=Count("registrations", filter=Q(registrations__status="pending")),
            )
        ]

        revenue = {k: int(Payment.objects.filter(kind=k).aggregate(s=Sum("amount"))["s"] or 0) for k in Payment.Kind.values}
        expenses_qs = Expense.objects.exclude(category=ExpenseCategory.EXCLUDED)
        expense_total = int(expenses_qs.aggregate(s=Sum("transaction__amount"))["s"] or 0)

        # Сүүлийн 30 хоногийн баталгаажсан орлого (гүйлгээний огноогоор).
        since = (now - timedelta(days=29)).date()
        rows = (
            Payment.objects.filter(transaction__posted_at__date__gte=since)
            .annotate(day=TruncDate("transaction__posted_at"))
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
            "event": {"name": event.name, "date": event.date, "venue": event.venue,
                      "days_left": (event.date - timezone.localdate()).days},
            "tickets": tickets,
            "tickets_total": {
                "limit": sum(t["limit"] for t in tickets),
                "reserved": sum(t["reserved"] for t in tickets),
                "paid": sum(t["paid"] for t in tickets),
                "used": sum(t["used"] for t in tickets),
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
        return Contest.objects.filter(event=current_event()).annotate(
            registered=Count("registrations", filter=~Q(registrations__status="cancelled")),
            paid=Count("registrations", filter=Q(registrations__status="paid")),
        )

    def perform_create(self, serializer):
        serializer.save(event=current_event())


class RegistrationViewSet(StaffMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = s.RegistrationSerializer

    def get_queryset(self):
        qs = ContestRegistration.objects.select_related("contest", "user").prefetch_related(
            "members", "payments__transaction"
        )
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

    @action(detail=True, methods=["post"], url_path="materials-review")
    def materials_review(self, request, pk=None):
        """Ая, зохиолыг баталгаажуулах эсвэл засуулахаар буцаах."""
        reg = self.get_object()
        decision = request.data.get("status")
        if decision not in (MaterialsStatus.APPROVED, MaterialsStatus.REJECTED):
            raise ValidationError({"status": "approved эсвэл rejected байна."})
        if not (reg.audio_file or reg.script_file):
            raise ValidationError("Илгээсэн файл алга.")
        note = (request.data.get("note") or "").strip()
        if decision == MaterialsStatus.REJECTED and not note:
            raise ValidationError({"note": "Юуг засах шаардлагатайг бичнэ үү."})
        reg.materials_status = decision
        reg.materials_note = note
        reg.save(update_fields=["materials_status", "materials_note"])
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


class TicketOrderViewSet(StaffMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = s.TicketOrderSerializer

    def get_queryset(self):
        delete_expired_orders()
        qs = TicketOrder.objects.select_related("ticket_type", "user", "ticket").prefetch_related("payments__transaction")
        qs = _filter(qs, self.request, "status", "ticket_type")
        if self.request.query_params.get("gift") in ("1", "true"):
            qs = qs.filter(is_gift=True)
        return _search(qs, self.request, "payment_code", "ticket__number", "phone", "email")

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


class TransactionViewSet(StaffMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = s.TransactionSerializer

    def get_queryset(self):
        qs = BankTransaction.objects.select_related(
            "payment__ticket_order__ticket_type", "payment__contest_registration"
        )
        qs = _filter(qs, self.request, "direction", "status")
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
        txn.status = TxnStatus.IGNORED
        txn.save(update_fields=["status"])
        return Response(self.get_serializer(txn).data)

    @action(detail=True, methods=["post"])
    def rematch(self, request, pk=None):
        txn = self._income()
        auto_match(txn)
        return Response(self.get_serializer(self.get_queryset().get(pk=txn.pk)).data)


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
        return Response([{"value": v, "label": l} for v, l in ExpenseCategory.choices])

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
        return response
