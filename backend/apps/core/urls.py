from django.urls import path

from . import views

urlpatterns = [
    path("health/live/", views.LiveView.as_view(), name="health-live"),
    path("health/", views.HealthView.as_view(), name="health"),
]
