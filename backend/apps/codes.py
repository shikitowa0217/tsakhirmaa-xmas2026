"""Давтагдахгүй, андуурагдахгүй том үсэг + тооны кодууд, гүйлгээний утгаас код хайх."""

import re
import secrets

# 0/O, 1/I/L зэрэг андуурагдах тэмдэгтүүдийг хассан.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_LETTERS = "".join(c for c in ALPHABET if c.isalpha())
_DIGITS = "".join(c for c in ALPHABET if c.isdigit())

# Тасалбарын захиалга: гүйлгээний утгад бичих 6 оронтой код (үсэг + тоо холилдсон).
TICKET_PAYMENT_CODE_LENGTH = 6
# Үүдэнд уншуулах тасалбарын дугаар (QR дотор шифрлэгдэнэ).
TICKET_NUMBER_LENGTH = 8
# Багийн косплей тэмцээн: "C" + 6 тэмдэгт.
CONTEST_PAYMENT_PREFIX = "C"
PAYMENT_CODE_BODY_LENGTH = 6

_TOKEN_RE = re.compile(rf"(?<![A-Z0-9])([{ALPHABET}]{{6,7}})(?![A-Z0-9])")


def random_code(length: int) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def mixed_code(length: int) -> str:
    """Үсэг, тоо хоёулаа орсон код — гүйлгээний утган дахь энгийн үгтэй андуурагдахгүй."""
    while True:
        code = random_code(length)
        if any(c in _LETTERS for c in code) and any(c in _DIGITS for c in code):
            return code


def unique_code(model, field: str, length: int, prefix: str = "", attempts: int = 30, mixed: bool = False) -> str:
    """DB-д байхгүй код олтол үүсгэнэ. Талбар нь unique=True тул давхцал DB түвшинд ч хамгаалагдана."""
    for _ in range(attempts):
        code = prefix + (mixed_code(length) if mixed else random_code(length))
        if not model.objects.filter(**{field: code}).exists():
            return code
    raise RuntimeError("Давтагдахгүй код үүсгэж чадсангүй.")


def is_ticket_payment_code(token: str) -> bool:
    return (
        len(token) == TICKET_PAYMENT_CODE_LENGTH
        and any(c in _LETTERS for c in token)
        and any(c in _DIGITS for c in token)
    )


def is_contest_payment_code(token: str) -> bool:
    return len(token) == PAYMENT_CODE_BODY_LENGTH + 1 and token.startswith(CONTEST_PAYMENT_PREFIX)


def find_payment_codes(text: str) -> list[str]:
    """Гүйлгээний утгаас боломжит кодуудыг олно (жижиг үсгээр бичсэн ч танина).

    Тасалбар: 6 оронтой (үсэг+тоо). Тэмцээн: C + 6.
    """
    found = []
    for token in _TOKEN_RE.findall((text or "").upper()):
        if is_ticket_payment_code(token) or is_contest_payment_code(token):
            found.append(token)
    return list(dict.fromkeys(found))
