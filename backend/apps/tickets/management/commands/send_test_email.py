from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "SMTP тохиргоог шалгах тест имэйл илгээнэ: manage.py send_test_email хүлээн_авагч@gmail.com"

    def add_arguments(self, parser):
        parser.add_argument("to")

    def handle(self, *args, to, **options):
        self.stdout.write(f"Backend: {settings.EMAIL_BACKEND}")
        self.stdout.write(f"Host: {settings.EMAIL_HOST or '(тохируулаагүй — консол руу хэвлэнэ)'}:{settings.EMAIL_PORT}")
        self.stdout.write(f"From: {settings.DEFAULT_FROM_EMAIL}")
        try:
            send_mail(
                "Cosplay X-Mas with Tsakhirmaa — тест имэйл",
                "SMTP тохиргоо зөв байна. Тасалбарын QR имэйл энэ хаягаас илгээгдэнэ.",
                settings.DEFAULT_FROM_EMAIL,
                [to],
            )
        except Exception as e:
            raise CommandError(f"Илгээж чадсангүй: {e}")
        self.stdout.write(self.style.SUCCESS(f"Илгээлээ → {to}"))
