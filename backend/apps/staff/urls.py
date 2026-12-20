from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

# SimpleRouter: DefaultRouter-ийн нэвтрэлтгүй нээгддэг API root (/api/admin/) хуудсыг үүсгэхгүй.
router = SimpleRouter()
router.register("program", views.ProgramViewSet, basename="staff-program")
router.register("faq", views.FaqViewSet, basename="staff-faq")
router.register("contests", views.ContestViewSet, basename="staff-contests")
router.register("registrations", views.RegistrationViewSet, basename="staff-registrations")
router.register("ticket-types", views.TicketTypeViewSet, basename="staff-ticket-types")
router.register("promo-codes", views.PromoCodeViewSet, basename="staff-promo-codes")
router.register("orders", views.TicketOrderViewSet, basename="staff-orders")
router.register("statements", views.StatementViewSet, basename="staff-statements")
router.register("transactions", views.TransactionViewSet, basename="staff-transactions")
router.register("expenses", views.ExpenseViewSet, basename="staff-expenses")
router.register("refunds", views.RefundViewSet, basename="staff-refunds")

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view()),
    path("event/", views.EventView.as_view()),
    path("finance/", views.FinanceView.as_view()),
    *router.urls,
]
