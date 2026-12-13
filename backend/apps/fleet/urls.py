"""Vehicles and registrations: manufacturers, models, ownership, registrations, QR, Blue Book,
driver assignments.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import (
    card_settings_views,
    chassis_policy_views,
    chassis_views,
    number_format_views,
    plate_settings_views,
    portal_views,
    review_views,
    views,
)

router = SimpleRouter()
router.register("manufacturers", views.ManufacturerViewSet, basename="fleet-manufacturer")
router.register("models", views.ModelViewSet, basename="fleet-model")
router.register("chassis", chassis_views.ChassisViewSet, basename="fleet-chassis")
router.register("vehicles", views.VehicleViewSet, basename="fleet-vehicle")
router.register("chassis-review", review_views.ChassisReviewViewSet, basename="chassis-review")
router.register("portal/models", portal_views.PortalModelViewSet, basename="portal-model")
router.register("portal/chassis", portal_views.PortalChassisViewSet, basename="portal-chassis")
router.register("portal/batches", portal_views.PortalBatchViewSet, basename="portal-batch")
router.register("portal", portal_views.PortalViewSet, basename="portal")

urlpatterns = [
    path(
        "chassis-policy/", chassis_policy_views.ChassisPolicyView.as_view(), name="chassis-policy"
    ),
    path(
        "chassis-policy/turn-all-off/",
        chassis_policy_views.TurnAllOffView.as_view(),
        name="chassis-policy-turn-all-off",
    ),
    path("card-settings/", card_settings_views.CardSettingsView.as_view(), name="card-settings"),
    path(
        "card-settings/preview/",
        card_settings_views.CardPreviewView.as_view(),
        name="card-settings-preview",
    ),
    path(
        "plate-settings/", plate_settings_views.PlateSettingsView.as_view(), name="plate-settings"
    ),
    path(
        "plate-settings/preview/",
        plate_settings_views.PlatePreviewView.as_view(),
        name="plate-settings-preview",
    ),
    path("number-format/", number_format_views.NumberFormatView.as_view(), name="number-format"),
    path(
        "number-format/preview/",
        number_format_views.NumberFormatPreviewView.as_view(),
        name="number-format-preview",
    ),
    path("", include(router.urls)),
]
