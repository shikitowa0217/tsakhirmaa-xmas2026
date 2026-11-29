"""Тэмцээний удирдамжийн (сайтын «Тэмцээний удирдамж» хэсэг) засагдах агуулга.

Админ хэсэг бүрийг засна; хоосон/дутуу утгыг DEFAULT_RULES-ээр нөхнө. Текст дотор **тод** гэж
бичвэл сайтад тодоор харагдана. Үзүүлбэрийн хугацаа, багийн хэмжээ нь бүртгэлийн логиктой
(PERFORMANCE_SECONDS) холбоотой тул энд засагдахгүй.
"""

from rest_framework import serializers

DEFAULT_RULES = {
    "lead": (
        "Зул сарын баяр, шинэ жилийг угтан косплэй уран бүтээлчдэд чадвараа дүгнэх, багаар нэг уран бүтээл "
        "дээр хамтран ажиллах, чөлөөт цагаа зөв, боловсон өнгөрүүлэх боломж олгох тэмцээн."
    ),
    "audience": "Косплэй, анимэ, дүрслэх болон тайзны урлагт дуртай уран бүтээлч, шинэ сонирхогч хэн бүхэнд нээлттэй.",
    "format_title": "Нэг шаттай",
    "format_sub": "тайзны үзүүлбэр",
    "requirements": [
        "Хувцас хэрэглэлийн **60-аас дээш хувийг** гараар урласан байна.",
        "Дүр нь заавал олон нийтэд хүрсэн **албан ёсны дүр** байна.",
        "Уран бүтээлийн сэдэв **чөлөөтэй**.",
    ],
    "criteria": [
        "Косплэй эд хэрэглэлийг өөрийн гараар урласан байдал",
        "Оёдол эсвэл наалт, хийц ажиллагааны цэвэр байдал",
        "Нүүр будалтын техник",
        "Дүрээ мэдрэх",
        "Үзүүлбэр дэх гүйцэтгэлийн хувь",
        "Нийт үзүүлбэрийн гүйцэтгэл",
        "Нийт үзүүлбэрийн найруулга",
    ],
    "scoring_note": (
        "Шүүгч бүр 7 шалгуураар нийт **70 оноо**-ны түвшинд дүгнэж, шагналт байрыг бүх шүүгчийн нийлбэр "
        "оноогоор тодруулна."
    ),
    "prizes": [
        {"place": 1, "amount": 1_500_000, "extras": ["Цом", "Өргөмжлөл", "Гарын бэлэг"]},
        {"place": 2, "amount": 1_000_000, "extras": ["Өргөмжлөл", "Гарын бэлэг"]},
        {"place": 3, "amount": 500_000, "extras": ["Өргөмжлөл", "Гарын бэлэг"]},
    ],
    "prize_note": "Шагналт байр багаар тооцогдоно.",
    "organizer": "Цахирмаа Хавар НҮТББ",
}

LABELS = {
    "lead": "Танилцуулга", "audience": "Хамрах хүрээ", "format_title": "Хэлбэр", "format_sub": "Хэлбэрийн тайлбар",
    "requirements": "Анхаарах зүйлс", "criteria": "Шүүлтийн шалгуур", "scoring_note": "Онооны тайлбар",
    "prizes": "Шагнал", "prize_note": "Шагналын тайлбар", "organizer": "Зохион байгуулагч",
}


def _error(key, message):
    # Админы хуудас «rules: <текст>» гэж шууд харуулна.
    return serializers.ValidationError(f"{LABELS[key]}: {message}")


TEXT_KEYS = ("lead", "audience", "format_title", "format_sub", "scoring_note", "prize_note", "organizer")
LIST_KEYS = ("requirements", "criteria")
MAX_TEXT = 2000
MAX_ITEMS = 20


def effective_rules(stored) -> dict:
    """Хадгалсан утгыг анхны утгатай нийлүүлнэ (байхгүй түлхүүрийг анхныхаар нь)."""
    stored = stored if isinstance(stored, dict) else {}
    return {key: stored.get(key, default) for key, default in DEFAULT_RULES.items()}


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
    """Админаас ирсэн удирдамжийг шалгана. Ирээгүй түлхүүрийг анхны утгаар нь үлдээнэ."""
    if not isinstance(value, dict):
        raise serializers.ValidationError("Удирдамж буруу форматтай.")
    unknown = set(value) - set(DEFAULT_RULES)
    if unknown:
        raise serializers.ValidationError(f"Танигдаагүй талбар: {', '.join(sorted(unknown))}")
    cleaned = {}
    for key, v in value.items():
        if key in TEXT_KEYS:
            cleaned[key] = _text(v, key)
        elif key in LIST_KEYS:
            cleaned[key] = _items(v, key)
        else:
            cleaned[key] = _prizes(v)
    return cleaned
