"""Тасалбарын шинэ урсгал:
- TicketOrder.payment_code — гүйлгээний утгад бичих 6 оронтой код (үсэг + тоо).
- Ticket — зөвхөн төлбөр баталгаажсаны дараа нэг захиалгад нэг тасалбар (8 оронтой дугаар, хүний тоо).
"""

import secrets

import django.db.models.deletion
from django.db import migrations, models

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LETTERS = "".join(c for c in ALPHABET if c.isalpha())
DIGITS = "".join(c for c in ALPHABET if c.isdigit())


def _code(length, used, mixed=False):
    while True:
        code = "".join(secrets.choice(ALPHABET) for _ in range(length))
        if mixed and not (any(c in LETTERS for c in code) and any(c in DIGITS for c in code)):
            continue
        if code not in used:
            used.add(code)
            return code


def before_schema(apps, schema_editor):
    Ticket = apps.get_model("tickets", "Ticket")
    TicketOrder = apps.get_model("tickets", "TicketOrder")
    # Хуучин (суудал тус бүрийн, төлөгдөөгүй ч үүсдэг) тасалбаруудыг устгана — шинэ урсгалд төлбөрийн дараа үүснэ.
    Ticket.objects.all().delete()
    used = set()
    for order in TicketOrder.objects.all():
        order.payment_code = _code(6, used, mixed=True)
        order.save(update_fields=["payment_code"])


def after_schema(apps, schema_editor):
    Ticket = apps.get_model("tickets", "Ticket")
    TicketOrder = apps.get_model("tickets", "TicketOrder")
    used = set(Ticket.objects.values_list("number", flat=True))
    for order in TicketOrder.objects.filter(status="paid"):
        Ticket.objects.create(
            order=order, number=_code(8, used), ticket_type_id=order.ticket_type_id, quantity=order.quantity,
            user_id=order.user_id, phone=order.phone, email=order.email, status="active",
        )


class Migration(migrations.Migration):
    dependencies = [("tickets", "0002_remove_ticket_code_ticketorder_email_sent_at_and_more")]

    operations = [
        migrations.RunPython(before_schema, migrations.RunPython.noop),
        migrations.RemoveField(model_name="ticketorder", name="ticket_code"),
        migrations.RemoveField(model_name="ticketorder", name="used_at"),
        migrations.RemoveField(model_name="ticketorder", name="email_sent_at"),
        migrations.AlterField(
            model_name="ticketorder",
            name="payment_code",
            field=models.CharField(editable=False, max_length=10, unique=True, verbose_name="Гүйлгээний утгын код"),
        ),
        migrations.AlterField(
            model_name="ticketorder",
            name="status",
            field=models.CharField(
                choices=[("pending", "Төлбөр хүлээгдэж буй"), ("paid", "Төлбөр баталгаажсан"), ("cancelled", "Цуцлагдсан")],
                default="pending", max_length=20, verbose_name="Төлөв",
            ),
        ),
        migrations.AlterField(
            model_name="ticket",
            name="order",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE, related_name="ticket", to="tickets.ticketorder"
            ),
        ),
        migrations.AddField(
            model_name="ticket",
            name="number",
            field=models.CharField(default="", editable=False, max_length=8, unique=True, verbose_name="Тасалбарын дугаар"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="ticket",
            name="quantity",
            field=models.PositiveSmallIntegerField(default=1, verbose_name="Хүний тоо"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="ticket",
            name="email_sent_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="Имэйл илгээсэн"),
        ),
        migrations.AlterField(
            model_name="ticket",
            name="status",
            field=models.CharField(
                choices=[("active", "Хүчинтэй"), ("used", "Ашиглагдсан"), ("cancelled", "Цуцлагдсан")],
                default="active", max_length=20, verbose_name="Төлөв",
            ),
        ),
        migrations.RunPython(after_schema, migrations.RunPython.noop),
    ]
