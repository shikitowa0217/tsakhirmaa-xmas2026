from django.urls import path

from . import views

urlpatterns = [
    path("orders/", views.OrderCreateView.as_view()),
    path("orders/<str:payment_code>/", views.OrderLookupView.as_view()),
    path("guest/orders/", views.GuestOrderCreateView.as_view()),
    path("guest/orders/<str:token>/", views.GuestOrderView.as_view()),
    path("guest/orders/<str:token>/claim/", views.GuestOrderClaimView.as_view()),
    path("guest/orders/<str:token>/promo/", views.GuestOrderPromoView.as_view()),
    path("guest/orders/<str:token>/pay/", views.GuestOrderPayView.as_view()),
    path("guest/orders/<str:token>/check-payment/", views.GuestOrderCheckPaymentView.as_view()),
    path("guest/orders/<str:token>/cancel/", views.GuestOrderCancelView.as_view()),
    path("my/", views.MyOrdersView.as_view()),
    path("my/<str:payment_code>/promo/", views.MyOrderPromoView.as_view()),
    path("my/<str:payment_code>/pay/", views.MyOrderPayView.as_view()),
    path("my/<str:payment_code>/check-payment/", views.MyOrderCheckPaymentView.as_view()),
    path("my/<str:payment_code>/cancel/", views.MyOrderCancelView.as_view()),
    path("check-in/", views.CheckInView.as_view()),
    path("scan/", views.CheckInView.as_view()),  # дараа хийгдэх уншигч апп-д
    path("qr/<str:token>/", views.TicketQrImageView.as_view()),  # имэйл доторх QR зураг
]
