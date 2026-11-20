"""Төлбөр баталгаажсан захиалгын тасалбарыг QR кодтой имэйлээр илгээнэ."""

import io
import logging
from datetime import timedelta

import qrcode
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import escape

from .models import OrderStatus, Ticket, TicketOrder

log = logging.getLogger(__name__)

# Алдаа гарвал 2, 4, 8 ... минутын дараа дахин оролдоно. Үүнээс хойш админ гараар дахин илгээнэ.
EMAIL_MAX_ATTEMPTS = 6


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
    except Exception:  # SMTP алдаа — worker дахин оролдоно, эсвэл админ гараар дахин илгээнэ.
        log.warning("Тасалбарын имэйл илгээж чадсангүй: order=%s", order_id, exc_info=True)
        return False
    Ticket.objects.filter(pk=ticket.pk).update(email_sent_at=timezone.now())
    return True


def pending_ticket_emails():
    """Имэйл нь хараахан очоогүй, илгээх цаг нь болсон хүчинтэй тасалбарууд."""
    now = timezone.now()
    return (
        Ticket.objects.filter(
            email_sent_at__isnull=True,
            status=Ticket.Status.ACTIVE,
            order__status=OrderStatus.PAID,
            email_attempts__lt=EMAIL_MAX_ATTEMPTS,
        )
        .filter(Q(email_next_try_at__isnull=True) | Q(email_next_try_at__lte=now))
        .exclude(email="")
    )


def failed_ticket_emails():
    """Бүх оролдлого амжилтгүй болсон (админ гараар дахин илгээх шаардлагатай) тасалбарууд."""
    return Ticket.objects.filter(
        email_sent_at__isnull=True, status=Ticket.Status.ACTIVE, email_attempts__gte=EMAIL_MAX_ATTEMPTS,
    ).exclude(email="")


def send_pending_ticket_emails(limit: int = 3) -> int:
    """Worker-ээс дуудна: email_sent_at хоосон тасалбарын имэйлийг илгээнэ. Илгээсэн тоог буцаана.

    Нэг удаад цөөн (limit) илгээнэ — хооронд нь OTP дараалал хүлээлгүй явна.
    """
    sent = 0
    for _ in range(limit):
        with transaction.atomic():
            ticket = (
                pending_ticket_emails().select_for_update(skip_locked=True, of=("self",))
                .order_by("created_at").first()
            )
            if ticket is None:
                break
            if send_ticket_email(ticket.order_id):
                sent += 1
                continue
            attempts = ticket.email_attempts + 1
            Ticket.objects.filter(pk=ticket.pk).update(
                email_attempts=attempts, email_next_try_at=timezone.now() + timedelta(minutes=2 ** attempts),
            )
            if attempts >= EMAIL_MAX_ATTEMPTS:
                log.error(
                    "Тасалбарын имэйл %s удаа амжилтгүй: order=%s — админаас «дахин илгээх»-ийг ашиглана уу.",
                    attempts, ticket.order_id,
                )
    return sent
