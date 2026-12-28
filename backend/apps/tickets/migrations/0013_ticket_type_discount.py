"""Тасалбарын төрөлд хугацаатай хямдрал: хямдралын үнэ, эхлэх, дуусах хугацаа."""

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0018_faq_missing_email"),
        ("tickets", "0012_checkout_step"),
    ]

    operations = [
        migrations.AddField(
            model_name="tickettype",
            name="discount_end",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="Хямдрал дуусах"
            ),
        ),
        migrations.AddField(
            model_name="tickettype",
            name="discount_price",
            field=models.PositiveIntegerField(
                blank=True,
                null=True,
                validators=[django.core.validators.MinValueValidator(1)],
                verbose_name="Хугацаатай хямдралын үнэ (₮)",
            ),
        ),
        migrations.AddField(
            model_name="tickettype",
            name="discount_start",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="Хямдрал эхлэх"
            ),
        ),
        migrations.AddConstraint(
            model_name="tickettype",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("discount_end", None),
                        ("discount_price", None),
                        ("discount_start", None),
                    ),
                    models.Q(
                        ("discount_end__gt", models.F("discount_start")),
                        ("discount_end__isnull", False),
                        ("discount_price__isnull", False),
                        ("discount_start__isnull", False),
                    ),
                    _connector="OR",
                ),
                name="ticket_type_discount_period",
                violation_error_message="Хямдралын үнэ, эхлэх, дуусах хугацааг бүгдийг оруулна. Дуусах нь эхлэхээс хойш байна.",
            ),
        ),
        migrations.AddConstraint(
            model_name="tickettype",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("discount_price", None),
                    ("discount_price__lt", models.F("price")),
                    _connector="OR",
                ),
                name="ticket_type_discount_below_price",
                violation_error_message="Хямдралын үнэ ердийн үнээс бага байх ёстой.",
            ),
        ),
    ]
