from django.http import Http404
from rest_framework import permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tickets.throttles import GuestInvoiceThrottle, QPayInvoiceThrottle

from .qpay_services import QPayUnavailable, open_guest_invoice, open_invoice, request_check
from .serializers import QPayInvoiceSerializer


class QPayInvoiceView(APIView):
    """Өөрийн төлөгдөөгүй захиалга, тэмцээний бүртгэлийг QPay-ээр төлөх QR, банкны аппын холбоос."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [QPayInvoiceThrottle]

    def post(self, request, payment_code):
        return _invoice_response(open_invoice, request.user, payment_code)


class GuestQPayInvoiceView(APIView):
    """Нэвтрэхгүйгээр хийсэн захиалгыг QPay-ээр төлөх QR, банкны аппын холбоос."""

    authentication_classes = []
    throttle_classes = [GuestInvoiceThrottle]

    def post(self, request, token):
        return _invoice_response(open_guest_invoice, token)


def _invoice_response(open_, *args) -> Response:
    try:
        invoice = open_(*args)
    except QPayUnavailable as e:
        raise ValidationError({"detail": str(e)}) from e
    return Response(QPayInvoiceSerializer(invoice).data)


class QPayCallbackView(APIView):
    """QPay-ийн мэдэгдэл. Зөвхөн шалгах дараалалд оруулна — төлбөрийг worker QPay-ээс өөрөө асууж батална.

    Баримтад POST гэсэн; GET-ээр ирсэн ч мөн адил хүлээн авна (үр дүн нь зөвхөн дахин шалгах).
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = []

    def post(self, request, token):
        if not request_check(token):
            raise Http404
        return Response({"status": "SUCCESS"})

    get = post
