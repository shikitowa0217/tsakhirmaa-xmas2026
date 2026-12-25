from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.events.views import ContentVersionView, CurrentEventView
from config.health import HealthView

admin.site.site_header = "Cosplay X-Mas with Tsakhirmaa — Удирдлага"
admin.site.site_title = "Cosplay X-Mas with Tsakhirmaa"

p = settings.URL_PREFIX

urlpatterns = [
    # Next.js /admin-тай давхцахгүйн тулд Django admin нөөц зам дээр.
    path(f"{p}django-admin/", admin.site.urls),
    path(f"{p}api/admin/", include("apps.staff.urls")),
    path(f"{p}api/event/", CurrentEventView.as_view()),
    path(f"{p}api/event/version/", ContentVersionView.as_view()),
    path(f"{p}api/health/", HealthView.as_view()),
    path(f"{p}api/auth/", include("apps.accounts.urls")),
    path(f"{p}api/tickets/", include("apps.tickets.urls")),
    path(f"{p}api/payments/", include("apps.payments.urls")),
    path(f"{p}api/contest/", include("apps.contest.urls")),
    path(f"{p}api/optcg/", include("apps.contest.optcg")),
]
