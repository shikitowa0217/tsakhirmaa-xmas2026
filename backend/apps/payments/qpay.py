"""QPay Merchant V2 API клиент (https://developer.qpay.mn/mn/docs/merchant?version=2.0.0).

Зөвхөн HTTP-ийг мэднэ: захиалга, төлбөрийн логик qpay_services.py-д.
* Token-ийг процессын санах ойд хадгална. `expires_in` нь үлдсэн секунд биш, дуусах Unix timestamp.
* 401/403 ирвэл token-ийг шинээр авч, хүсэлтийг НЭГ л удаа давтана (QPay-ийн шаардлага).
* Token, нууц үгийг log, алдааны текстэд бичихгүй.
"""

import base64
import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

TOKEN_EXPIRY_MARGIN_SECONDS = 60
AUTH_FAILURE_STATUSES = (401, 403)
# QPay-ийн хүлээн авах хамгийн бага дүн (₮).
MIN_AMOUNT = 10


class QPayError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class CreatedInvoice:
    invoice_id: str
    qr_text: str
    qr_image: str
    short_url: str
    bank_links: list[dict]


@dataclass(frozen=True)
class PaymentInfo:
    payment_id: str
    invoice_id: str
    status: str
    amount: Decimal
    fee: Decimal
    currency: str
    paid_at: datetime

    @property
    def is_paid(self) -> bool:
        return self.status == "PAID" and self.currency == "MNT"


def is_configured() -> bool:
    return all((settings.QPAY_BASE_URL, settings.QPAY_USERNAME, settings.QPAY_PASSWORD, settings.QPAY_INVOICE_CODE))


# ---------- HTTP, token ----------

_token_lock = threading.Lock()
_token = {"value": "", "expires_at": 0.0}


def forget_token() -> None:
    with _token_lock:
        _token.update(value="", expires_at=0.0)


def _send(method: str, path: str, authorization: str, body: dict | None = None) -> dict:
    headers = {"Authorization": authorization, "Accept": "application/json", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    request = Request(f"{settings.QPAY_BASE_URL.rstrip('/')}{path}", data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=settings.QPAY_TIMEOUT) as response:
            raw = response.read()
        result = json.loads(raw) if raw else {}
    except HTTPError as e:
        raise QPayError(f"{method} {path}: HTTP {e.code} {_error_code(e)}".strip(), status=e.code) from None
    except (OSError, ValueError) as e:  # сүлжээ, timeout, JSON биш хариу
        raise QPayError(f"{method} {path}: {type(e).__name__}") from None
    return result if isinstance(result, dict) else {}


def _error_code(error: HTTPError) -> str:
    """QPay-ийн алдааны код (`message`), жишээ нь INVOICE_CODE_INVALID."""
    try:
        return str(json.loads(error.read()).get("message", ""))[:100]
    except (OSError, ValueError, AttributeError):
        return ""


def _access_token() -> str:
    with _token_lock:
        if _token["value"] and time.time() < _token["expires_at"] - TOKEN_EXPIRY_MARGIN_SECONDS:
            return _token["value"]
        credentials = base64.b64encode(f"{settings.QPAY_USERNAME}:{settings.QPAY_PASSWORD}".encode()).decode()
        result = _send("POST", "/v2/auth/token", f"Basic {credentials}")
        try:
            _token.update(value=result["access_token"], expires_at=float(result["expires_in"]))
        except (KeyError, TypeError, ValueError):
            raise QPayError("Token-ий хариу буруу форматтай.") from None
        return _token["value"]


def _call(method: str, path: str, body: dict | None = None) -> dict:
    try:
        return _send(method, path, f"Bearer {_access_token()}", body)
    except QPayError as e:
        if e.status not in AUTH_FAILURE_STATUSES:
            raise
    forget_token()
    return _send(method, path, f"Bearer {_access_token()}", body)


# ---------- Үйлдлүүд ----------

def create_invoice(*, number: str, receiver_code: str, description: str, amount: int, callback_url: str) -> CreatedInvoice:
    result = _call("POST", "/v2/invoice", {
        "invoice_code": settings.QPAY_INVOICE_CODE,
        "sender_invoice_no": number,
        "invoice_receiver_code": receiver_code,
        "invoice_description": description,
        "amount": amount,
        "allow_partial": False,
        "allow_exceed": False,
        "callback_url": callback_url,
    })
    if not result.get("invoice_id") or not result.get("qr_image"):
        raise QPayError("Нэхэмжлэхийн хариу дутуу байна.")
    return CreatedInvoice(
        invoice_id=str(result["invoice_id"]),
        qr_text=result.get("qr_text") or "",
        qr_image=result["qr_image"],
        short_url=result.get("qPay_shortUrl") or "",
        bank_links=result.get("urls") or [],
    )


def cancel_invoice(invoice_id: str) -> None:
    _call("DELETE", f"/v2/invoice/{quote(invoice_id, safe='')}")


def payments_of_invoice(invoice_id: str) -> list[PaymentInfo]:
    """Нэхэмжлэхийн гүйлгээнүүд. Зөвхөн callback ирсний дараа дуудна (QPay байнга шалгахыг хориглодог).

    payment/check-ийн мөрийн бүтэц баримтад байхгүй тул зөвхөн payment_id-г авч, дэлгэрэнгүйг
    баримтжуулсан GET /v2/payment/{id}-аас уншина.
    """
    result = _call("POST", "/v2/payment/check", {
        "object_type": "INVOICE", "object_id": invoice_id, "offset": {"page_number": 1, "page_limit": 100},
    })
    try:
        payment_ids = [str(row["payment_id"]) for row in result.get("rows") or []]
    except (KeyError, TypeError):
        raise QPayError("payment/check-ийн мөрөнд payment_id алга.") from None
    return [_payment(payment_id) for payment_id in payment_ids]


def _payment(payment_id: str) -> PaymentInfo:
    result = _call("GET", f"/v2/payment/{quote(payment_id, safe='')}")
    try:
        return PaymentInfo(
            payment_id=payment_id,
            invoice_id=str(result["object_id"]),
            status=result["payment_status"],
            amount=Decimal(str(result["payment_amount"])),
            fee=Decimal(str(result.get("payment_fee") or 0)),
            currency=result["payment_currency"],
            paid_at=_parse_time(result["payment_date"]),
        )
    except (KeyError, TypeError, ValueError, InvalidOperation):
        raise QPayError("Гүйлгээний хариу буруу форматтай.") from None


def _parse_time(value: str) -> datetime:
    parsed = parse_datetime(value)
    if parsed is None:
        raise ValueError(value)
    return parsed if timezone.is_aware(parsed) else timezone.make_aware(parsed)
