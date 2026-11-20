from django.core.management.base import BaseCommand

from apps.tickets.services import cancel_expired_orders


class Command(BaseCommand):
    help = "Төлөх хугацаа (UNPAID_ORDER_TTL_HOURS) дууссан захиалгуудыг цуцална (cron-оор ажиллуулна)."

    def handle(self, *args, **options):
        self.stdout.write(f"Цуцалсан захиалга: {cancel_expired_orders()}")
