from django.urls import path

from . import views

urlpatterns = [
    path("", views.ContestListView.as_view()),
    path("my/", views.MyContestRegistrationsView.as_view()),
    path("team/<str:token>/", views.SharedRegistrationView.as_view()),
    path("registrations/<int:pk>/materials/", views.MaterialsUploadView.as_view()),
    path("registrations/<int:pk>/materials/<str:kind>/", views.MaterialsDownloadView.as_view()),
    path("<slug:slug>/registrations/", views.ContestRegistrationCreateView.as_view()),
]
