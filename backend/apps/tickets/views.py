from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .emails import qr_png
from .models import OrderStatus, Ticket, TicketOrder
from .qr import read_qr_token
from .serializers import CreateOrderSerializer, TicketOrderSerializer
from .services import CheckInError, check_in, create_order, delete_expired_orders


class OrderCreateView(APIView):
    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        delete_expired_orders()
        d = serializer.validated_data
        order = create_order(
            ticket_type_id=d["ticket_type"],
            quantity=d["quantity"],
            user=request.user,
            phone=d.get("phone", ""),
            email=d.get("email", ""),
        )
        return Response(TicketOrderSerializer(order).data, status=status.HTTP_201_CREATED)


class LookupThrottle(AnonRateThrottle):
    rate = "30/hour"


class OrderLookupView(APIView):
    """Нэвтрээгүй хэрэглэгч төлбөрийн код + имэйлээр захиалгаа шалгана."""

    throttle_classes = [LookupThrottle]

    def get(self, request, payment_code):
        email = (request.query_params.get("email") or "").strip().lower()
        order = get_object_or_404(TicketOrder, payment_code=payment_code.upper(), email__iexact=email)
        return Response(TicketOrderSerializer(order).data)


class MyOrdersView(generics.ListAPIView):
    serializer_class = TicketOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Зөвхөн төлбөр баталгаажсан (тасалбар үүссэн) захиалгууд.
        return (
            TicketOrder.objects.filter(user=self.request.user, status=OrderStatus.PAID, ticket__isnull=False)
            .select_related("ticket_type", "ticket")
        )


class CheckInView(APIView):
    """Үүдэнд QR (шифрлэгдсэн токен) эсвэл 8 оронтой дугаар уншуулна (зөвхөн ажилтан).

    200 → нэвтрүүлнэ (хэдэн хүн); 409 → аль хэдийн ашиглагдсан; 404 → олдсонгүй/хуурамч QR.
    """

    permission_classes = [permissions.IsAdminUser]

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
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = []

    def get(self, request, token):
        number = read_qr_token(token)
        if not number or not Ticket.objects.filter(number=number).exists():
            raise Http404
        response = HttpResponse(qr_png(token), content_type="image/png")
        # Токен өөрчлөгддөггүй тул удаан cache-лэнэ.
        response["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
