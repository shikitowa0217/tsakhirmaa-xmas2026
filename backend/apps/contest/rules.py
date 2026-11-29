"""Тэмцээний удирдамжийн (сайтын «Тэмцээний удирдамж» хэсэг) засагдах агуулга.

Агуулга зөвхөн админы тохиргооноос (Contest.rules) ирнэ — кодонд анхны текст байхгүй. Хадгалаагүй
хэсэг хоосон буцаж, сайтад харагдахгүй. Текст дотор **тод** гэж бичвэл сайтад тодоор харагдана.
"""

from rest_framework import serializers

LABELS = {
    "lead": "Танилцуулга", "audience": "Хамрах хүрээ", "format_title": "Хэлбэр", "format_sub": "Хэлбэрийн тайлбар",
    "requirements": "Анхаарах зүйлс", "criteria": "Шүүлтийн шалгуур", "scoring_note": "Онооны тайлбар",
    "prizes": "Шагнал", "prize_note": "Шагналын тайлбар", "organizer": "Зохион байгуулагч",
}


def _error(key, message):
    # Админы хуудас «rules: <текст>» гэж шууд харуулна.
    return serializers.ValidationError(f"{LABELS[key]}: {message}")


TEXT_KEYS = ("lead", "audience", "format_title", "format_sub", "scoring_note", "prize_note", "organizer")
MAX_TEXT = 2000
MAX_ITEMS = 20


def effective_rules(stored) -> dict:
    """Бүх түлхүүртэй бүтэц: хадгалаагүй хэсэг хоосон текст / хоосон жагсаалт."""
    stored = stored if isinstance(stored, dict) else {}
    return {key: stored.get(key, "" if key in TEXT_KEYS else []) for key in LABELS}


def _text(value, key) -> str:
    if not isinstance(value, str):
        raise _error(key, "Текст байх ёстой.")
    value = value.strip()
    if len(value) > MAX_TEXT:
        raise _error(key, f"{MAX_TEXT} тэмдэгтээс хэтэрсэн байна.")
    return value


def _items(value, key) -> list[str]:
    if not isinstance(value, list):
        raise _error(key, "Жагсаалт байх ёстой.")
    items = [_text(v, key) for v in value]
    items = [v for v in items if v]
    if len(items) > MAX_ITEMS:
        raise _error(key, f"Хамгийн ихдээ {MAX_ITEMS} мөр.")
    return items


def _prizes(value) -> list[dict]:
    if not isinstance(value, list) or len(value) > 10:
        raise _error("prizes", "Шагналын жагсаалт (10 хүртэл) байх ёстой.")
    prizes = []
    for p in value:
        if not isinstance(p, dict):
            raise _error("prizes", "Шагнал буруу форматтай.")
        try:
            place, amount = int(p.get("place")), int(p.get("amount") or 0)
        except (TypeError, ValueError):
            raise _error("prizes", "Байр, дүн нь тоо байх ёстой.") from None
        if not 1 <= place <= 10 or amount < 0:
            raise _error("prizes", "Байр 1–10 хооронд, дүн сөрөг биш байх ёстой.")
        prizes.append({"place": place, "amount": amount, "extras": _items(p.get("extras") or [], "prizes")})
    places = [p["place"] for p in prizes]
    if len(set(places)) != len(places):
        raise _error("prizes", "Нэг байр давхардсан байна.")
    return sorted(prizes, key=lambda p: p["place"])


def clean_rules(value) -> dict:
    """Админаас ирсэн удирдамжийг шалгана (ирсэн түлхүүрүүдийг л буцаана)."""
    if not isinstance(value, dict):
        raise serializers.ValidationError("Удирдамж буруу форматтай.")
    unknown = set(value) - set(LABELS)
    if unknown:
        raise serializers.ValidationError(f"Танигдаагүй талбар: {', '.join(sorted(unknown))}")
    cleaned = {}
    for key, v in value.items():
        if key in TEXT_KEYS:
            cleaned[key] = _text(v, key)
        elif key == "prizes":
            cleaned[key] = _prizes(v)
        else:
            cleaned[key] = _items(v, key)
    return cleaned
