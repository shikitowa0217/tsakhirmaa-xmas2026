import hashlib

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class ByGuestTokenMixin:
    """IP-аар биш захиалгаар (`guest_token`) тоолно: гар утасны олон хэрэглэгч оператортоо нэг IP хуваалцдаг."""

    def get_cache_key(self, request, view):
        ident = hashlib.sha256(view.kwargs["token"].encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}


class PromoThrottle(UserRateThrottle):
    """Промо код таах (brute force) оролдлогыг хязгаарлана — зөвхөн код илгээсэн хүсэлтийг тоолно."""

    scope = "promo"
    rate = "30/hour"

    def allow_request(self, request, view):
        return not request.data.get("promo_code") or super().allow_request(request, view)


class GuestOrderThrottle(AnonRateThrottle):
    scope = "guest_order"


class QPayInvoiceThrottle(UserRateThrottle):
    """QPay-ээс QR авах хүсэлт."""

    scope = "qpay_invoice"
    rate = "60/hour"


class GuestInvoiceThrottle(ByGuestTokenMixin, QPayInvoiceThrottle):
    scope = "qpay_guest_invoice"


class PaymentCheckThrottle(UserRateThrottle):
    """«Гүйлгээг шалгах» товч QPay руу шууд хүсэлт явуулдаг. QPay хэт ойр давтамжаар асуухыг хориглодог."""

    scope = "payment_check"
    rate = "6/min"


class GuestPaymentCheckThrottle(ByGuestTokenMixin, PaymentCheckThrottle):
    scope = "guest_payment_check"


class LookupThrottle(AnonRateThrottle):
    rate = "30/hour"
