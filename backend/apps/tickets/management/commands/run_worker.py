import logging
import signal
import threading
import time

from django.core.management.base import BaseCommand
from django.db import connection

from apps.accounts import outbox
from apps.payments import qpay_services
from apps.tickets.emails import send_pending_ticket_emails
from apps.tickets.services import cancel_expired_orders
from config import health

log = logging.getLogger(__name__)

POLL_SECONDS = 2  # OTP хэдэн секундэд хүрэх ёстой тул ойр ойрхон шалгана
EXPIRE_EVERY = 60  # захиалга 15 минут хүчинтэй тул хугацаа дуусмагц үлдэгдлийг чөлөөлнө
HEARTBEAT_EVERY = 30


class Command(BaseCommand):
    help = (
        "Арын ажлууд: OTP/мэдэгдлийн дараалал, тасалбарын имэйл (email_sent_at хоосон), "
        "QPay төлбөр шалгах, төлөх хугацаа дууссан захиалгыг цуцлах. Docker-ийн scheduler контейнерт байнга ажиллана."
    )

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Нэг удаа ажиллаад гарна (тест, cron).")

    def handle(self, *args, once=False, **options):
        stop = threading.Event()
        # Docker SIGTERM илгээхэд одоогийн ажлаа дуусгаад гарна (PID 1 үед анхдагчаар үл тоодог).
        previous = {sig: signal.signal(sig, lambda *_: stop.set()) for sig in (signal.SIGTERM, signal.SIGINT)}
        try:
            self.loop(stop, once)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)

    def loop(self, stop, once):
        last_expire = last_beat = float("-inf")
        log.info("Worker эхэллээ")
        while not stop.is_set():
            busy = False
            try:
                busy |= outbox.process() > 0
                busy |= send_pending_ticket_emails() > 0
                busy |= qpay_services.process_checks() > 0
                busy |= qpay_services.process_cancellations() > 0
                now = time.monotonic()
                if now - last_expire >= EXPIRE_EVERY:
                    cancelled = cancel_expired_orders()
                    if cancelled:
                        log.info("Төлөх хугацаа дууссан %s захиалга цуцаллаа", cancelled)
                    last_expire = now
                if now - last_beat >= HEARTBEAT_EVERY:
                    health.beat()
                    last_beat = now
            except Exception:
                log.exception("Worker-ийн алдаа")
                # DB холболт тасарсан байж магадгүй — дараагийн удаа шинээр холбогдоно.
                connection.close()
                stop.wait(5)
            if once:
                break
            if not busy:
                stop.wait(POLL_SECONDS)
        log.info("Worker зогслоо")
