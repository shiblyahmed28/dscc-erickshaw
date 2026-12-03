"""Manufacturer module API URLs (X5.1): /api/v1/manufacturing/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("speedometers", views.SpeedometerViewSet, basename="speedometer")

urlpatterns = [
    path(
        "applications/<uuid:pk>/issue/",
        views.ManufacturerIssueView.as_view(),
        name="manufacturer-issue",
    ),
    *router.urls,
]
