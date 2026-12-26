import hashlib

from django.core.cache import cache
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from .emails import qr_png
from .guest import cancel_guest_order, create_guest_order, guest_order
from .models import Ticket, TicketOrder
from .qr import read_qr_token
from .serializers import (
    CreateGuestOrderSerializer, CreateOrderSerializer, PromoCheckSerializer, TicketOrderSerializer,
)
from .services import CheckInError, cancel_own_order, check_in, create_order, find_promo, ticket_type_on_sale


QR_CACHE_SECONDS = 30 * 24 * 3600


class PromoThrottle(UserRateThrottle):
    """Промо код таах (brute force) оролдлогыг хязгаарлана — зөвхөн код илгээсэн хүсэлтийг тоолно.

    Шалгах болон захиалах endpoint нэг тоолуур (scope) хуваалцана.
    """

    scope = "promo"
    rate = "30/hour"

    def allow_request(self, request, view):
        if not (request.data.get("promo_code") or request.data.get("code")):
            return True
        return super().allow_request(request, view)


class OrderCreateView(APIView):
    """Тасалбар захиалах — зөвхөн нэвтэрсэн хэрэглэгч, нэг хүнд нэг төлөгдөөгүй захиалга."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [AnonRateThrottle, PromoThrottle]

    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        order = create_order(
            ticket_type_id=d["ticket_type"], quantity=d["quantity"], user=request.user, promo_code=d["promo_code"],
        )
        return Response(TicketOrderSerializer(order).data, status=status.HTTP_201_CREATED)


class GuestOrderThrottle(AnonRateThrottle):
    scope = "guest_order"


class GuestOrderCreateView(APIView):
    """Нэвтрэхгүйгээр захиалах. `guest_token`-ыг зөвхөн энэ хариунд өгнө — захиалга, тасалбараа түүгээр харна."""

    authentication_classes = []
    throttle_classes = [GuestOrderThrottle, PromoThrottle]

    def post(self, request):
        serializer = CreateGuestOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        order = create_guest_order(
            ticket_type_id=d["ticket_type"], quantity=d["quantity"], promo_code=d["promo_code"],
            full_name=d["full_name"], phone=d["phone"], email=d["email"],
        )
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
        return Response(TicketOrderSerializer(guest_order(token)).data, headers={"Cache-Control": "no-store"})


class GuestOrderCancelView(APIView):
    """Зочин өөрийн төлөгдөөгүй захиалгыг цуцлах."""

    authentication_classes = []

    def post(self, request, token):
        return Response(TicketOrderSerializer(cancel_guest_order(token)).data)


class PromoCheckView(APIView):
    """Промо кодыг шалгаж, сонгосон тасалбар, тоонд ногдох хөнгөлөлтийг буцаана (захиалга үүсгэхгүй)."""

    throttle_classes = [PromoThrottle]

    def post(self, request):
        serializer = PromoCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        ticket_type = ticket_type_on_sale(d["ticket_type"])
        promo = find_promo(d["code"], ticket_type)
        subtotal = ticket_type.price * d["quantity"]
        discount = promo.discount_for(ticket_type.price, d["quantity"])
        return Response({
            "code": promo.code,
            "discount_type": promo.discount_type,
            "discount_value": promo.discount_value,
            "subtotal": subtotal,
            "discount_amount": discount,
            "amount_due": subtotal - discount,
        })


class LookupThrottle(AnonRateThrottle):
    rate = "30/hour"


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


class MyOrderCancelView(APIView):
    """Өөрийн төлөгдөөгүй захиалгыг цуцлах."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, payment_code):
        order = cancel_own_order(request.user, payment_code)
        return Response(TicketOrderSerializer(order).data)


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
