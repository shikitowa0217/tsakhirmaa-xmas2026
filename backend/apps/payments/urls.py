from django.urls import path

from . import views

urlpatterns = [
    path("qpay/orders/<str:payment_code>/", views.QPayInvoiceView.as_view()),
    path("qpay/guest/<str:token>/", views.GuestQPayInvoiceView.as_view()),
    path("qpay/callback/<str:token>/", views.QPayCallbackView.as_view()),
]
