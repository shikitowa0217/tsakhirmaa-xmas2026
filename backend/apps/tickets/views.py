import hashlib

from django.core.cache import cache
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.payments.qpay_services import QPayUnavailable, check_open_invoice, open_order_invoice
from apps.payments.serializers import QPayInvoiceSerializer

from .checkout import set_promo, start_payment
from .emails import qr_png
from .guest import claim_guest_order, create_guest_order, guest_order, guest_order_for_update, start_guest_payment
from .models import OrderStatus, PaymentMethod, Ticket, TicketOrder
from .qr import read_qr_token
from .serializers import (
    CreateOrderSerializer, OrderPromoSerializer, PayGuestOrderSerializer, PayOrderSerializer, TicketOrderSerializer,
)
from .services import CheckInError, cancel_unpaid_order, check_in, create_order, own_order_for_update
from .throttles import (
    GuestInvoiceThrottle, GuestOrderThrottle, GuestPaymentCheckThrottle, LookupThrottle, PaymentCheckThrottle, PromoThrottle,
    QPayInvoiceThrottle,
)


QR_CACHE_SECONDS = 30 * 24 * 3600


def order_response(order: TicketOrder, **extra) -> Response:
    # Зочны захиалга QR тасалбартай тул хаана ч cache-лэгдэх ёсгүй.
    return Response({**TicketOrderSerializer(order).data, **extra}, headers={"Cache-Control": "no-store"})


class OrderCreateView(APIView):
    """Тасалбар захиалах — зөвхөн нэвтэрсэн хэрэглэгч, нэг хүнд нэг төлөгдөөгүй захиалга."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        order = create_order(ticket_type_id=d["ticket_type"], quantity=d["quantity"], user=request.user)
        return Response(TicketOrderSerializer(order).data, status=status.HTTP_201_CREATED)


class GuestOrderCreateView(APIView):
    """Нэвтрэхгүйгээр захиалах. `guest_token`-ыг зөвхөн энэ хариунд өгнө — захиалга, тасалбараа түүгээр харна."""

    authentication_classes = []
    throttle_classes = [GuestOrderThrottle]

    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        order = create_guest_order(ticket_type_id=d["ticket_type"], quantity=d["quantity"])
        return Response(
            {**TicketOrderSerializer(order).data, "guest_token": order.guest_token}, status=status.HTTP_201_CREATED,
        )


class GuestOrderView(APIView):
    """Зочны захиалга; төлөгдсөн бол QR тасалбартай.

    Throttle тавихгүй: төлбөр хүлээх үед хуудас хэдэн секунд тутам асуудаг, токеныг таах боломжгүй.
    """

    authentication_classes = []
    throttle_classes = []

    def get(self, request, token):
        return order_response(guest_order(token))


class GuestOrderClaimView(APIView):
    """Зочноор эхлүүлсэн захиалгыг нэвтэрсэн хэрэглэгчийн бүртгэлд шилжүүлэх."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, token):
        return order_response(claim_guest_order(request.user, token))


# ---------- Төлөгдөөгүй захиалга дээрх үйлдлүүд: өөрийн (нэвтэрсэн) ба зочны ----------

class OwnOrderMixin:
    """/my/<payment_code>/... — нэвтэрсэн хэрэглэгчийн өөрийн захиалга."""

    permission_classes = [permissions.IsAuthenticated]

    def order_for_update(self) -> TicketOrder:
        return own_order_for_update(self.request.user, self.kwargs["payment_code"])


class GuestOrderMixin:
    """/guest/orders/<token>/... — токеноор нээх зочны захиалга."""

    authentication_classes = []

    def order_for_update(self) -> TicketOrder:
        return guest_order_for_update(self.kwargs["token"])


class OrderCancelView(APIView):
    @transaction.atomic
    def post(self, request, **kwargs):
        order = self.order_for_update()
        cancel_unpaid_order(order)
        return order_response(order)


class MyOrderCancelView(OwnOrderMixin, OrderCancelView):
    pass


class GuestOrderCancelView(GuestOrderMixin, OrderCancelView):
    pass


class OrderPromoView(APIView):
    """Захиалгад промо код хэрэглэх, хасах (`promo_code: ""`)."""

    throttle_classes = [AnonRateThrottle, PromoThrottle]

    @transaction.atomic
    def post(self, request, **kwargs):
        serializer = OrderPromoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = self.order_for_update()
        set_promo(order, serializer.validated_data["promo_code"])
        return order_response(order)


class MyOrderPromoView(OwnOrderMixin, OrderPromoView):
    pass


class GuestOrderPromoView(GuestOrderMixin, OrderPromoView):
    pass


def qpay_response(order: TicketOrder) -> Response:
    """QPay төлбөр эхэлсэн захиалга, QR-тайгаа (`qpay_invoice`) хамт: хэрэглэгч QR-ыг дахин хүсэлтээр хүлээхгүй."""
    if order.status == OrderStatus.PAID:  # 0₮ захиалгад тасалбарыг шууд олгосон
        return order_response(order, qpay_invoice=None)
    try:
        invoice = open_order_invoice(order)
    except QPayUnavailable as e:
        raise ValidationError({"detail": str(e)}) from e
    return order_response(order, qpay_invoice=QPayInvoiceSerializer(invoice).data)


class MyOrderPayView(OwnOrderMixin, APIView):
    """«Төлбөр төлөх»: төлбөрийн арга тогтооно. QPay бол QR-ыг мөн буцаана."""

    throttle_classes = [QPayInvoiceThrottle]

    def post(self, request, payment_code):
        serializer = PayOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        method = serializer.validated_data["method"]
        with transaction.atomic():
            order = self.order_for_update()
            start_payment(order, method)
        return qpay_response(order) if method == PaymentMethod.QPAY else order_response(order, qpay_invoice=None)


class GuestOrderPayView(GuestOrderMixin, APIView):
    """Зочны «Төлбөр төлөх»: нэр, утас, имэйл шаардана, зөвхөн QPay. QR-ыг мөн буцаана."""

    throttle_classes = [GuestInvoiceThrottle]

    def post(self, request, token):
        serializer = PayGuestOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            order = self.order_for_update()
            start_guest_payment(order, **serializer.validated_data)
        return qpay_response(order)


class CheckPaymentView(APIView):
    """«Гүйлгээг шалгах»: QPay-ээс төлбөрийг шууд асуугаад захиалгын шинэ төлөвийг буцаана."""

    def post(self, request, **kwargs):
        order = self.order()
        try:
            check_open_invoice(order)
        except QPayUnavailable as e:
            raise ValidationError({"detail": str(e)}) from e
        # Төлөгдсөн бол төлөв, тасалбар нь өөр объектоор хадгалагдсан тул дахин уншина.
        return order_response(self.order())


class MyOrderCheckPaymentView(CheckPaymentView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [PaymentCheckThrottle]

    def order(self) -> TicketOrder:
        return get_object_or_404(self.request.user.ticket_orders, payment_code=self.kwargs["payment_code"].upper())


class GuestOrderCheckPaymentView(CheckPaymentView):
    authentication_classes = []
    throttle_classes = [GuestPaymentCheckThrottle]

    def order(self) -> TicketOrder:
        return guest_order(self.kwargs["token"])


class OrderLookupView(APIView):
    """Төлбөрийн код + имэйлээр захиалгаа шалгана (өмнө нь нэвтрэхгүйгээр хийсэн захиалгад)."""

    throttle_classes = [LookupThrottle]

    def get(self, request, payment_code):
        email = (request.query_params.get("email") or "").strip().lower()
        order = get_object_or_404(TicketOrder, payment_code=payment_code.upper(), email__iexact=email)
        return Response(TicketOrderSerializer(order).data)


class MyOrdersView(generics.ListAPIView):
    serializer_class = TicketOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    pagination_class = None

    def get_queryset(self):
        # Бүх захиалга: төлбөр хүлээгдэж буй, баталгаажсан (QR-тай), цуцлагдсан.
        # Хугацаа дууссаныг worker цуцална (GET дээр өгөгдөл өөрчлөхгүй).
        return (
            TicketOrder.objects.filter(user=self.request.user)
            .select_related("ticket_type", "ticket", "promo_code")
            .prefetch_related("payments", "refunds")
            .order_by("-created_at")
        )


def can_check_in(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active and (user.is_staff or user.is_gate_staff))


class IsGateStaff(permissions.BasePermission):
    """Админ эсвэл «Үүдний ажилтан» (QR уншигч апп). Үүдний ажилтан өөр админ API-д хандахгүй."""

    def has_permission(self, request, view):
        return can_check_in(request.user)


class CheckInView(APIView):
    """Үүдэнд QR (шифрлэгдсэн токен) эсвэл 8 оронтой дугаар уншуулна (админ, үүдний ажилтан).

    200 → нэвтрүүлнэ (хэдэн хүн); 409 → аль хэдийн ашиглагдсан; 404 → олдсонгүй/хуурамч QR.
    """

    permission_classes = [IsGateStaff]

    def post(self, request):
        value = request.data.get("qr") or request.data.get("code") or ""
        try:
            ticket = check_in(value)
        except CheckInError as e:
            body = {"detail": e.message}
            if e.ticket:
                body.update(number=e.ticket.number, quantity=e.ticket.quantity, used_at=e.ticket.used_at)
            return Response(body, status=e.status)
        return Response({
            "ok": True,
            "number": ticket.number,
            "quantity": ticket.quantity,
            "ticket_type": ticket.ticket_type.name,
            "message": f"{ticket.quantity} хүн нэвтрүүлнэ.",
        })


class TicketQrImageView(APIView):
    """Имэйл доторх <img>-д зориулсан QR зураг (PNG).

    URL-д тасалбарын дугаар биш, шифрлэгдсэн токен байна. Хуурамч эсвэл байхгүй тасалбарт 404.

    Throttle тавихгүй: Gmail зэрэг имэйлийн proxy олон хэрэглэгчийн зургийг цөөн IP-аас татдаг.
    Оронд нь cache-ээр хамгаална — nginx (proxy_cache) давхаргад, мөн энд PNG-г Django cache-д хадгална.
    Хуурамч токен Fernet-ийн HMAC шалгалтаар (DB-д хүрэхээс өмнө) хямдхан унана.
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = []

    def get(self, request, token):
        key = "ticket-qr:" + hashlib.sha256(token.encode()).hexdigest()
        png = cache.get(key)
        if png is None:
            number = read_qr_token(token)
            if not number or not Ticket.objects.filter(number=number).exists():
                raise Http404
            png = qr_png(token)
            cache.set(key, png, QR_CACHE_SECONDS)
        response = HttpResponse(png, content_type="image/png")
        # Токен өөрчлөгддөггүй тул удаан cache-лэнэ.
        response["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
