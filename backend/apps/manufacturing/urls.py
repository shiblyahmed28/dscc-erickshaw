"""Manufacturer module API URLs (X5.1): /api/v1/manufacturing/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import portal_views, views

router = SimpleRouter()
router.register("speedometers", views.SpeedometerViewSet, basename="speedometer")
router.register(
    "portal/applications",
    portal_views.PortalApplicationViewSet,
    basename="manufacturer-application",
)

urlpatterns = [
    path(
        "applications/<uuid:pk>/issue/",
        views.ManufacturerIssueView.as_view(),
        name="manufacturer-issue",
    ),
    *router.urls,
]
