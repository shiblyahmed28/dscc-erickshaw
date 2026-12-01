from django.urls import path

from . import views

urlpatterns = [
    path("report/", views.report, name="hub-report"),
    path("totals/", views.totals, name="hub-totals"),
]
