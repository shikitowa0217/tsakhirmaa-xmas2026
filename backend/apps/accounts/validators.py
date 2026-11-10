import re
import unicodedata

from django.core.exceptions import ValidationError

_PHONE_RE = re.compile(r"^\d{8}$")


def normalize_phone(value: str) -> str:
    """Монгол дугаарыг 8 оронтой хэлбэрт оруулна (+976, зай, зураас хасна; ９ г.м. өргөн тоог энгийн болгоно)."""
    text = unicodedata.normalize("NFKC", value or "")
    digits = "".join(ch for ch in text if ch.isascii() and ch.isdigit())
    if digits.startswith("976") and len(digits) == 11:
        digits = digits[3:]
    return digits


def validate_phone(value: str) -> None:
    if not _PHONE_RE.match(normalize_phone(value)):
        raise ValidationError("Утасны дугаар 8 оронтой байх ёстой.")
