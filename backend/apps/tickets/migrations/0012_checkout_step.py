"""Төлбөрийн тусдаа алхам: сонгосон төлбөрийн арга, хямдрахаас өмнөх үнэ, төлөхөөс өмнө хоосон байх холбоо барих мэдээлэл."""

import apps.accounts.validators
from django.db import migrations, models


def set_method_of_unpaid_orders(apps, schema_editor):
    """Өмнө нь дансны мэдээлэл, 12 цагийн хугацаа авсан захиалгууд дансаар төлөх хэвээр харагдана. Зочин зөвхөн QPay-тэй."""
    unpaid = apps.get_model("tickets", "TicketOrder").objects.filter(status="pending")
    unpaid.filter(guest_token__isnull=True).update(payment_method="bank")
    unpaid.filter(guest_token__isnull=False).update(payment_method="qpay")


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0011_guest_order"),
    ]

    operations = [
        migrations.AddField(
            model_name="ticketorder",
            name="payment_method",
            field=models.CharField(
                blank=True,
                choices=[("qpay", "QPay"), ("bank", "Дансаар шилжүүлэх")],
                help_text="Хоосон бол захиалагч «Төлбөр төлөх» товч дараагүй байна.",
                max_length=10,
                verbose_name="Сонгосон төлбөрийн арга",
            ),
        ),
        migrations.AddField(
            model_name="tickettype",
            name="original_price",
            field=models.PositiveIntegerField(
                blank=True, null=True, verbose_name="Хямдрахаас өмнөх үнэ (₮)"
            ),
        ),
        migrations.AlterField(
            model_name="ticketorder",
            name="email",
            field=models.EmailField(blank=True, max_length=254, verbose_name="Имэйл"),
        ),
        migrations.AlterField(
            model_name="ticketorder",
            name="phone",
            field=models.CharField(
                blank=True,
                max_length=8,
                validators=[apps.accounts.validators.validate_phone],
                verbose_name="Утас",
            ),
        ),
        migrations.RunPython(set_method_of_unpaid_orders, migrations.RunPython.noop),
    ]
