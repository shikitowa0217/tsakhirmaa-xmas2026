from django.conf import settings
from django.shortcuts import get_object_or_404

from .models import Event


def current_event() -> Event:
    return get_object_or_404(Event, slug=getattr(settings, "EVENT_SLUG", "xmas2026"))


def bank_info() -> dict:
    return {
        "bank": settings.PAYMENT_BANK_NAME,
        "account_number": settings.PAYMENT_ACCOUNT_NUMBER,
        "account_holder": settings.PAYMENT_ACCOUNT_HOLDER,
        "iban": settings.PAYMENT_IBAN,
    }
