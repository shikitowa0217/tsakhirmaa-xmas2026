from django.core.management.base import BaseCommand

from apps.tickets.services import delete_expired_orders


class Command(BaseCommand):
    help = "2 хоногийн дотор төлөгдөөгүй захиалгуудыг устгана (cron-оор ажиллуулна)."

    def handle(self, *args, **options):
        self.stdout.write(f"Устгасан захиалга: {delete_expired_orders()}")
