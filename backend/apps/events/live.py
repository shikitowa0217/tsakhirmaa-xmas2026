"""Админаас засагдсан агуулгыг сайтад шууд (realtime) харуулах.

Event, хөтөлбөр, FAQ, тасалбарын төрөл, тэмцээн хадгалагдах/устах бүрт (staff API, Django admin аль алинд):
  1) Next.js-ийн server cache-ийг (lib/eventServer.ts, tag "event") шууд хүчингүй болгоно —
     frontend-ийн /xmas2026/internal/revalidate руу Docker сүлжээгээр POST.
  2) Дараа нь «агуулгын хувилбар»-ыг шинэчилнэ. Нээлттэй байгаа хуудсууд /api/event/version/-ийг
     асууж, өөрчлөгдсөнийг мэдмэгц өгөгдлөө дахин татна (components/LiveUpdates.tsx).

Дараалал чухал: хувилбарыг cache цэвэрлэсний ДАРАА шинэчилнэ. Эс тэгвэл browser шинэ хувилбарыг
хараад дахин татахад Next хуучин cache-ээ буцааж, дараагийн өөрчлөлт хүртэл хуучин хэвээр үлдэнэ.
"""

import logging
import threading
import time
import urllib.request

from django.conf import settings
from django.core.cache import cache
from django.db import connections, transaction

logger = logging.getLogger(__name__)

VERSION_KEY = "site_content_version"


def content_version() -> int:
    v = cache.get(VERSION_KEY)
    if v is None:
        # Cache хоосорсон (анх эсвэл цэвэрлэгдсэн) — шинэ утга тавина. Нээлттэй хуудсууд нэг удаа дахин татна.
        cache.add(VERSION_KEY, int(time.time() * 1000), timeout=None)
        v = cache.get(VERSION_KEY, 0)
    return v


def _bump_version():
    cache.set(VERSION_KEY, int(time.time() * 1000), timeout=None)


def _revalidate_frontend():
    url = settings.FRONTEND_REVALIDATE_URL
    headers = {"X-Revalidate-Secret": settings.REVALIDATE_SECRET} if settings.REVALIDATE_SECRET else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="POST", headers=headers), timeout=5):
            pass
    except Exception:
        # Амжилтгүй бол server-ийн хэсэг cacheLife-ийн хугацаагаар (≤1 минут) шинэчлэгдэнэ.
        logger.warning("Frontend cache цэвэрлэж чадсангүй: %s", url, exc_info=True)


def _publish():
    try:
        _revalidate_frontend()
        _bump_version()
    finally:
        # Тусдаа thread-д нээгдсэн DB холболтыг (DB cache) хаана.
        connections.close_all()


def content_changed(**kwargs):
    """post_save / post_delete receiver. Transaction commit болсны дараа л ажиллана."""

    def run():
        if settings.FRONTEND_REVALIDATE_URL:
            # Хүсэлтийг (админы хадгалах) хүлээлгэхгүйн тулд арын thread-д.
            threading.Thread(target=_publish, daemon=True).start()
        else:
            _bump_version()

    transaction.on_commit(run)
