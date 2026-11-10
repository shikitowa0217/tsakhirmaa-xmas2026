"""Тасалбарын QR: 8 оронтой дугаарыг серверийн нууц түлхүүрээр шифрлэнэ (Fernet = AES + HMAC).

QR-ийг хуулж/зохиож хуурамчаар үүсгэх боломжгүй; зөвхөн сервер тайлж дугаарыг мэднэ.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

QR_PREFIX = "XMT1."  # загварын хувилбар — ирээдүйд солиход ялгах


def _fernet() -> Fernet:
    key = getattr(settings, "TICKET_QR_KEY", "") or ""
    if not key:
        # Тусдаа түлхүүр тохируулаагүй бол SECRET_KEY-ээс тогтвортой түлхүүр гаргана.
        key = base64.urlsafe_b64encode(hashlib.sha256(f"{settings.SECRET_KEY}:ticket-qr".encode()).digest()).decode()
    return Fernet(key.encode())


def make_qr_token(ticket_number: str) -> str:
    return QR_PREFIX + _fernet().encrypt(ticket_number.encode()).decode()


def read_qr_token(token: str) -> str | None:
    """Шифрийг тайлж тасалбарын дугаарыг буцаана. Хуурамч/эвдэрсэн бол None."""
    token = (token or "").strip()
    if not token.startswith(QR_PREFIX):
        return None
    try:
        return _fernet().decrypt(token[len(QR_PREFIX):].encode()).decode()
    except (InvalidToken, ValueError):
        return None
