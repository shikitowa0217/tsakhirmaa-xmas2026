"""Төлбөр баталгаажсан захиалгын тасалбарыг QR кодтой имэйлээр илгээнэ."""

import io
import logging

import qrcode
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.html import escape

from .models import Ticket, TicketOrder

log = logging.getLogger(__name__)


def qr_png(data: str) -> bytes:
    img = qrcode.make(data, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def qr_image_url(token: str) -> str:
    """Имэйлд харуулах QR зургийн бүтэн холбоос (TicketQrImageView)."""
    return f"{settings.SITE_URL}/{settings.URL_PREFIX}api/tickets/qr/{token}/"


def send_ticket_email(order_id: int) -> bool:
    """Амжилттай илгээвэл True. Алдаа гарвал log-д бичээд False (хуулга импортыг унагахгүй)."""
    order = TicketOrder.objects.select_related("ticket_type__event").filter(pk=order_id).first()
    ticket = getattr(order, "ticket", None) if order else None
    if order is None or ticket is None or order.status != "paid" or not ticket.email:
        return False
    event = order.ticket_type.event
    number = ticket.number
    subject = f"{event.name} — таны тасалбар ({number})"
    if settings.EVENT_DATE_TBA:
        when = "Огноо, байршлыг тун удахгүй зарлана."
    elif settings.EVENT_VENUE_TBA:
        when = f"{event.date:%Y.%m.%d} · {event.start_time:%H:%M}–{event.end_time:%H:%M} · Байршлыг тун удахгүй зарлана."
    else:
        when = f"{event.date:%Y.%m.%d} · {event.start_time:%H:%M}–{event.end_time:%H:%M} · {event.venue}"
    qr_url = qr_image_url(ticket.qr_token)
    intro = "Танд үнэгүй тасалбар олголоо." if order.is_gift else "Таны төлбөр баталгаажлаа."
    text = (
        f"Сайн байна уу,\n\n"
        f"{intro}\n"
        f"Тасалбарын дугаар: {number}\n"
        f"{order.ticket_type.name} — {ticket.quantity} хүн\n{when}\n\n"
        f"Үүдэнд QR кодоо уншуулж нэвтэрнэ. Нэг QR {ticket.quantity} хүнд хүчинтэй.\n"
        f"QR код: {qr_url}\n\n"
        f"{settings.EVENT_ORGANIZER}"
    )
    html = f"""
<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#012554">
  <h2 style="margin:0 0 4px">{escape(event.name)}</h2>
  <p style="margin:0 0 16px;color:#416b96">{escape(when)}</p>
  <p>{intro} Үүдэнд доорх QR кодыг уншуулж нэвтэрнэ.</p>
  <div style="text-align:center;padding:16px;border:1px solid #b7c3d4;border-radius:12px">
    <img src="{escape(qr_url)}" alt="Тасалбарын QR код" width="260" height="260" style="display:block;margin:auto">
    <p style="font-size:24px;letter-spacing:4px;font-weight:bold;margin:12px 0 4px">{escape(number)}</p>
    <p style="margin:0">{escape(order.ticket_type.name)} — {ticket.quantity} хүн</p>
  </div>
  <p style="color:#416b96;font-size:13px">QR харагдахгүй бол <a href="{escape(qr_url)}">энд дарж</a> нээнэ үү (хавсралтад ч бий).<br>
  QR кодоо бусдад бүү дамжуулаарай — нэг удаа уншуулмагц хүчингүй болно.<br>
  {escape(settings.EVENT_ORGANIZER)}</p>
</div>"""
    try:
        png = qr_png(ticket.qr_token)
        msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [ticket.email])
        msg.attach_alternative(html, "text/html")
        # HTML дотор холбоосоор харуулна; гаднын зураг хаадаг програмд зориулж файл болгон ч хавсаргана.
        msg.attach(f"ticket-{number}.png", png, "image/png")
        msg.send()
    except Exception:  # SMTP алдаа импортыг зогсоохгүй — админ дахин илгээж болно.
        log.exception("Тасалбарын имэйл илгээж чадсангүй: order=%s", order_id)
        return False
    Ticket.objects.filter(pk=ticket.pk).update(email_sent_at=timezone.now())
    return True
