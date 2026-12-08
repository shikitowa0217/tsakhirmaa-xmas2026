from django.urls import path

from . import desk, views

urlpatterns = [
    path("", views.ContestListView.as_view()),
    path("my/", views.MyContestRegistrationsView.as_view()),
    path("team/<str:token>/", views.SharedRegistrationView.as_view()),
    path("registrations/<int:pk>/", views.MyContestRegistrationUpdateView.as_view()),
    path("registrations/<int:pk>/materials/", views.MaterialsUploadView.as_view()),
    path("registrations/<int:pk>/materials/<str:kind>/", views.MaterialsDownloadView.as_view()),
    path("registrations/<int:pk>/materials/<str:kind>/link/", views.MaterialsLinkView.as_view()),
    path("materials/file/<str:token>/", views.MaterialsLinkDownloadView.as_view()),
    # Тэмцээн хариуцагчийн самбар — "<slug>/registrations/"-аас өмнө байх ёстой.
    path("desk/registrations/", desk.DeskRegistrationsView.as_view()),
    path("desk/registrations/<int:pk>/review/", desk.DeskMaterialsReviewView.as_view()),
    path("desk/export/", desk.DeskExportView.as_view()),
    path("<slug:slug>/registrations/", views.ContestRegistrationCreateView.as_view()),
]
