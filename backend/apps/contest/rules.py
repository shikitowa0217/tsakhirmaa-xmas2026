"""Тэмцээний удирдамжийн (сайтын «Тэмцээний удирдамж» хэсэг) засагдах агуулга.

Агуулга зөвхөн админы тохиргооноос (Contest.rules) ирнэ — кодонд анхны текст байхгүй. Хадгалаагүй
хэсэг хоосон буцаж, сайтад харагдахгүй. (Косплей тэмцээнийх: frontend/src/lib/cosplayRules.ts.) Текст дотор **тод** гэж бичвэл сайтад тодоор харагдана.

Шүүлтийн шалгуур (criteria) — бүлгүүдийн жагсаалт:
    [{"title": "Хувцас", "items": [{"name": "...", "description": "...", "points": 15}, ...]}, ...]
Бүлгийн оноо, нийт оноо хадгалагдахгүй — мөрүүдийн нийлбэрээс сайт дээр тооцно.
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


MAX_GROUPS = 10
MAX_POINTS = 1000


def _legacy_criteria(value):
    """Хуучин хэлбэр (мөр бүр нэг шалгуур — текстийн жагсаалт)-ийг нэг гарчиггүй бүлэг болгоно."""
    if isinstance(value, list) and value and all(isinstance(v, str) for v in value):
        return [{"title": "", "items": [{"name": v, "description": "", "points": 0} for v in value]}]
    return value


def effective_rules(stored) -> dict:
    """Бүх түлхүүртэй бүтэц: хадгалаагүй хэсэг хоосон текст / хоосон жагсаалт."""
    stored = stored if isinstance(stored, dict) else {}
    rules = {key: stored.get(key, "" if key in TEXT_KEYS else []) for key in LABELS}
    rules["criteria"] = _legacy_criteria(rules["criteria"])
    return rules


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


def _criteria(value) -> list[dict]:
    key = "criteria"
    value = _legacy_criteria(value)
    if not isinstance(value, list) or len(value) > MAX_GROUPS:
        raise _error(key, f"Бүлгийн жагсаалт ({MAX_GROUPS} хүртэл) байх ёстой.")
    groups = []
    for g in value:
        if not isinstance(g, dict) or not isinstance(g.get("items", []), list):
            raise _error(key, "Бүлэг буруу форматтай.")
        items = []
        for it in g.get("items") or []:
            if not isinstance(it, dict):
                raise _error(key, "Шалгуур буруу форматтай.")
            name = _text(it.get("name", ""), key)
            if not name:
                continue
            try:
                points = int(it.get("points") or 0)
            except (TypeError, ValueError):
                raise _error(key, "Оноо нь тоо байх ёстой.") from None
            if not 0 <= points <= MAX_POINTS:
                raise _error(key, f"Оноо 0–{MAX_POINTS} хооронд байх ёстой.")
            items.append({"name": name, "description": _text(it.get("description", ""), key), "points": points})
        if len(items) > MAX_ITEMS:
            raise _error(key, f"Нэг бүлэгт хамгийн ихдээ {MAX_ITEMS} шалгуур.")
        if items:
            groups.append({"title": _text(g.get("title", ""), key), "items": items})
    return groups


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
        elif key == "criteria":
            cleaned[key] = _criteria(v)
        else:
            cleaned[key] = _items(v, key)
    return cleaned
