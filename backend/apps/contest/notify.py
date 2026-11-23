"""Ая, зохиолыг засуулахаар буцаасныг багт имэйл, SMS-ээр мэдэгдэх.

Шууд илгээхгүй — `accounts.outbox` дараалалд нэмж worker (`manage.py run_worker`) илгээнэ: хариу удахгүй,
SMTP/SMS түр унасан ч дахин оролдоно. Тайлбар (хувийн мэдээлэл байж болно) payload-д шифрлэгдэж хадгалагдана.
"""

import json
from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from apps.accounts import outbox

PURPOSE = "materials"
# Ихэнх gateway 2 хэсэг (≈306 тэмдэгт) хүртэл нэг мессеж болгон нийлүүлдэг.
SMS_MAX_LENGTH = 300

_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "ye", "ё": "yo", "ж": "j", "з": "z", "и": "i",
    "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "ө": "u", "п": "p", "р": "r", "с": "s",
    "т": "t", "у": "u", "ү": "u", "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "i",
    "ы": "ii", "ь": "i", "э": "e", "ю": "yu", "я": "ya",
}


def to_latin(text: str) -> str:
    """Монгол кирилл → латин. Зарим SMS gateway кирилл үсгийг гажуудуулдаг тул SMS-д латинаар бичнэ."""
    out = []
    for ch in text:
        latin = _LATIN.get(ch.lower())
        if latin is None:
            out.append(ch)
        elif ch.isupper():
            out.append(latin.capitalize())
        else:
            out.append(latin)
    return "".join(out)


def registration_url(slug: str) -> str:
    return f"{settings.SITE_URL}/{settings.URL_PREFIX}contest/{slug}/registration"


def enqueue_rejected(reg) -> None:
    """Дуудагчийн transaction-д нэмнэ — бүртгэл хадгалагдсаны дараа л илгээгдэнэ."""
    payload = json.dumps(
        {
            "team": reg.team_name,
            "contest": reg.contest.name,
            "note": reg.materials_note,
            "url": registration_url(reg.contest.slug),
        },
        ensure_ascii=False,
    )
    if reg.contact_email:
        outbox.enqueue("email", reg.contact_email, PURPOSE, payload, ttl=outbox.NOTICE_TTL)
    if reg.contact_phone:
        outbox.enqueue("sms", reg.contact_phone, PURPOSE, payload, ttl=outbox.NOTICE_TTL)


def deliver(channel: str, destination: str, payload: str) -> None:
    from apps.accounts import otp

    data = json.loads(payload)
    if channel == "email":
        send_rejected_email(destination, data)
    else:
        otp.send_sms(destination, rejected_sms_text(data))


def rejected_sms_text(data: dict) -> str:
    head = f"Cosplay X-Mas: {to_latin(data['team'])} bagiin ay/zohiolyg zasuulahaar butsaalaa. Shaltgaan: "
    tail = " Delgerengui: email-ee shalgana uu."
    note = " ".join(to_latin(data["note"]).split())
    room = SMS_MAX_LENGTH - len(head) - len(tail)
    if len(note) > room:
        note = note[: max(room - 3, 0)].rstrip() + "..."
    return head + note + tail


def send_rejected_email(email: str, data: dict) -> None:
    team, contest, note, url = data["team"], data["contest"], data["note"], data["url"]
    subject = f"{contest}: ая, зохиолоо засна уу"
    text = (
        f"Сайн байна уу,\n\n"
        f"«{team}» багийн илгээсэн ая/бичлэг, зохиолыг засуулахаар буцаалаа.\n\n"
        f"Шалтгаан:\n{note}\n\n"
        f"Засаад дахин илгээнэ үү: {url}\n\n"
        f"{settings.EVENT_ORGANIZER}"
    )
    html = f"""
<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#012554">
  <h2 style="margin:0 0 12px">Ая, зохиолоо засна уу</h2>
  <p>«{escape(team)}» багийн {escape(contest)}-д илгээсэн ая/бичлэг, зохиолыг засуулахаар буцаалаа.</p>
  <p style="margin:0 0 4px;font-weight:bold">Шалтгаан:</p>
  <p style="white-space:pre-line;padding:12px 16px;border:1px solid #b7c3d4;border-radius:12px;margin:0 0 16px">{escape(note)}</p>
  <p><a href="{escape(url)}" style="display:inline-block;padding:10px 18px;background:#012554;color:#fff;border-radius:999px;text-decoration:none">Засаад дахин илгээх</a></p>
  <p style="color:#416b96;font-size:13px">{escape(settings.EVENT_ORGANIZER)}</p>
</div>"""
    msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [email])
    msg.attach_alternative(html, "text/html")
    msg.send()
