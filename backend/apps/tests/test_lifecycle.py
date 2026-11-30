import builtins
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.events.models import Event
from apps.tickets import services
from apps.tickets.models import OrderStatus, TicketOrder, TicketType


class OrderLifecycleTests(TestCase):
    def setUp(self):
        event = Event.objects.get(slug="xmas2026")
        self.tt = TicketType.objects.create(event=event, name="VIP", price=10000, sales_limit=10,
                                            sales_end=timezone.now() + timedelta(days=5))
        self.user = User.objects.create_user("a@gmail.com", "99112233", "Str0ng-pass!")

    def order(self):
        return services.create_order(ticket_type_id=self.tt.id, quantity=1, user=self.user)

    def test_expire_does_not_cancel_order_paid_meanwhile(self):
        order = self.order()
        TicketOrder.objects.filter(pk=order.pk).update(expires_at=timezone.now() - timedelta(minutes=1))

        def list_then_pay(qs):
            ids = builtins.list(qs)
            # SELECT-ийн дараа, UPDATE-ээс өмнө төлбөр баталгаажсан.
            services.mark_order_paid(TicketOrder.objects.get(pk=order.pk))
            return ids

        with mock.patch.object(services, "list", side_effect=list_then_pay, create=True):
            self.assertEqual(services.cancel_expired_orders(), 0)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PAID)

    def test_reactivate_keeps_single_pending_order(self):
        old = self.order()
        services.cancel_order(old)
        self.order()
        with self.assertRaises(ValidationError):
            services.reactivate_order(old)
        old.refresh_from_db()
        self.assertEqual(old.status, OrderStatus.CANCELLED)

    def test_mark_order_paid_is_idempotent(self):
        order = self.order()
        ticket = services.mark_order_paid(order)
        first_paid_at = TicketOrder.objects.get(pk=order.pk).paid_at
        # Хуучирсан объектоор дахин дуудсан ч paid_at, тасалбар өөрчлөгдөхгүй.
        stale = TicketOrder.objects.get(pk=order.pk)
        stale.status, stale.paid_at = OrderStatus.PENDING, None
        self.assertEqual(services.mark_order_paid(stale).pk, ticket.pk)
        self.assertEqual(stale.paid_at, first_paid_at)
        self.assertEqual(TicketOrder.objects.get(pk=order.pk).paid_at, first_paid_at)

    def test_reading_orders_does_not_cancel_expired(self):
        order = self.order()
        TicketOrder.objects.filter(pk=order.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        me = APIClient()
        me.force_authenticate(self.user)
        self.assertEqual(me.get("/xmas2026/api/tickets/my/").status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PENDING)
        # Worker цуцална.
        self.assertEqual(services.cancel_expired_orders(), 1)
