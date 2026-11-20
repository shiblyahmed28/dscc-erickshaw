from django.urls import path

from . import views

urlpatterns = [
    path("me/", views.MeView.as_view(), name="iam-me"),
    path("me/preferences/", views.PreferencesView.as_view(), name="iam-me-preferences"),
]
