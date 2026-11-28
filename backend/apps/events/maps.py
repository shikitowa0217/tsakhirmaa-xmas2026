"""Google Maps-ийн embed кодоос src болон «Google Maps-д нээх» холбоосыг гаргана."""

import re
from urllib.parse import quote

EMBED_PREFIX = "https://www.google.com/maps/embed?"

_SRC_RE = re.compile(r"""src\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
# pb параметр доторх газрын ID: !1s0x<hex>:0x<cid hex>
_PLACE_RE = re.compile(r"!1s0x[0-9a-f]+(?::|%3A)0x([0-9a-f]+)", re.IGNORECASE)


def embed_src(value: str) -> str:
    """Бүтэн <iframe ...> код эсвэл зөвхөн src-г хүлээн авч, src-г буцаана. Google Maps embed биш бол ValueError."""
    value = (value or "").strip()
    if not value:
        return ""
    match = _SRC_RE.search(value)
    src = (match.group(1) if match else value).replace("&amp;", "&").strip()
    if not src.startswith(EMBED_PREFIX):
        raise ValueError("Google Maps-ийн «Embed a map» кодыг (эсвэл https://www.google.com/maps/embed?... холбоосыг) оруулна уу.")
    return src


def map_link(embed: str, venue: str = "") -> str:
    """Embed-ийн газрын ID-ээс Google Maps-ийн холбоос гаргана. Олдохгүй бол газрын нэрээр хайна."""
    if not embed:
        return ""
    match = _PLACE_RE.search(embed)
    if match:
        return f"https://maps.google.com/?cid={int(match.group(1), 16)}"
    return f"https://www.google.com/maps/search/?api=1&query={quote(venue)}" if venue else ""
