"""Тэмцээний материалын (ая, зохиол, бичлэг г.м.) файлын хэсгүүд.

Тэмцээн бүр `Contest.material_slots`-д ямар файл авахаа админ панелаас тохируулна:
    [{"key": "audio", "label": "Үзүүлбэрийн ая / бичлэг", "types": ["audio", "video"], "max_mb": 150}, ...]
Оролцогч хэсэг тус бүрт нэг файл байршуулна (RegistrationFile). Файл бүрийг тусдаа хүсэлтээр илгээдэг тул
nginx-ийн client_max_body_size (200m)-д багтахаар нэг файлын дээд хэмжээ MAX_MB.
"""

import os
import re
import secrets

from rest_framework import serializers

# Сонгож болох төрөл → (нэр, өргөтгөлүүд). Frontend: src/lib/materials.ts-ийн FILE_TYPE_LABELS.
FILE_TYPES = {
    "audio": ("Аудио", (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")),
    "video": ("Видео", (".mp4", ".mov", ".m4v", ".webm", ".mkv")),
    "document": ("Баримт бичиг", (".pdf", ".doc", ".docx", ".txt", ".odt")),
    "image": ("Зураг", (".jpg", ".jpeg", ".png", ".webp", ".heic")),
}
MAX_MB = 195
MAX_SLOTS = 10
KEY_RE = re.compile(r"^[a-z0-9_-]{1,40}$")

# Шинэ тэмцээн болон хуучин (audio_file/script_file) бүтцээс шилжүүлэхэд.
DEFAULT_SLOTS = [
    {"key": "audio", "label": "Үзүүлбэрийн ая / бичлэг", "label_en": "Performance music / video",
     "types": ["audio", "video"], "max_mb": 150},
    {"key": "script", "label": "Зохиол", "label_en": "Script", "types": ["document"], "max_mb": 10},
]


def default_slots():
    return [dict(s, types=list(s["types"])) for s in DEFAULT_SLOTS]


def extensions(slot) -> tuple[str, ...]:
    return tuple(ext for t in slot.get("types", []) for ext in FILE_TYPES.get(t, ("", ()))[1])


def public_slot(slot) -> dict:
    """Сайт, админд: өргөтгөл, `accept` бэлэн байдлаар."""
    exts = extensions(slot)
    return {**slot, "extensions": list(exts), "accept": ",".join(exts)}


def clean_slots(value) -> list[dict]:
    if not isinstance(value, list) or len(value) > MAX_SLOTS:
        raise serializers.ValidationError(f"Файлын хэсгийн жагсаалт ({MAX_SLOTS} хүртэл) байх ёстой.")
    slots, keys = [], set()
    for s in value:
        if not isinstance(s, dict):
            raise serializers.ValidationError("Файлын хэсэг буруу форматтай.")
        label = s.get("label")
        if not isinstance(label, str) or not label.strip():
            raise serializers.ValidationError("Файлын хэсгийн нэрийг бичнэ үү.")
        label = label.strip()
        if len(label) > 100:
            raise serializers.ValidationError(f"«{label[:20]}…»: нэр 100 тэмдэгтээс ихгүй.")
        # Англи нэр заавал биш (хоосон бол сайтад монгол нэр нь харагдана).
        label_en = s.get("label_en") or ""
        if not isinstance(label_en, str) or len(label_en.strip()) > 100:
            raise serializers.ValidationError(f"«{label}»: англи нэр 100 тэмдэгтээс ихгүй текст байна.")
        types = s.get("types")
        if not isinstance(types, list) or not types or any(t not in FILE_TYPES for t in types):
            raise serializers.ValidationError(f"«{label}»: файлын төрлөөс дор хаяж нэгийг сонгоно уу.")
        try:
            max_mb = int(s.get("max_mb"))
        except (TypeError, ValueError):
            raise serializers.ValidationError(f"«{label}»: хэмжээ нь тоо (MB) байх ёстой.") from None
        if not 1 <= max_mb <= MAX_MB:
            raise serializers.ValidationError(f"«{label}»: хэмжээ 1–{MAX_MB}MB хооронд байх ёстой.")
        # Түлхүүр нь файлтай холбогдох тул засахад өөрчлөгдөхгүй; шинэ хэсэгт автоматаар үүснэ.
        key = s.get("key")
        if not isinstance(key, str) or not KEY_RE.match(key) or key in keys:
            key = f"f{secrets.token_hex(3)}"
        keys.add(key)
        slot = {"key": key, "label": label, "types": [t for t in FILE_TYPES if t in types], "max_mb": max_mb}
        if label_en.strip():
            slot["label_en"] = label_en.strip()
        slots.append(slot)
    return slots


def check_upload(slot, f) -> None:
    ext = os.path.splitext(f.name)[1].lower()
    allowed = extensions(slot)
    if ext not in allowed:
        raise serializers.ValidationError({slot["key"]: f"Зөвшөөрөгдөх төрөл: {', '.join(allowed)}"})
    if f.size > slot["max_mb"] * 1024 * 1024:
        raise serializers.ValidationError({slot["key"]: f"Файлын хэмжээ {slot['max_mb']}MB-аас ихгүй байх ёстой."})


def files_data(reg) -> list[dict]:
    """Илгээсэн файлууд (тэмцээний тохиргооны дарааллаар; хасагдсан хэсгийн файл сүүлд)."""
    order = {s["key"]: i for i, s in enumerate(reg.contest.material_slots or [])}
    labels = {s["key"]: s["label"] for s in reg.contest.material_slots or []}
    labels_en = {s["key"]: s.get("label_en", "") for s in reg.contest.material_slots or []}
    files = sorted(reg.files.all(), key=lambda f: order.get(f.slot, len(order)))
    return [
        {"key": f.slot, "label": labels.get(f.slot, f.label), "label_en": labels_en.get(f.slot, ""),
         "name": os.path.basename(f.file.name), "uploaded_at": f.uploaded_at}
        for f in files
    ]
