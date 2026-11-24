"""Vehicles and registrations: manufacturers, models, ownership, registrations, QR, Blue Book,
driver assignments.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import chassis_views, number_format_views, plate_settings_views, views

router = SimpleRouter()
router.register("manufacturers", views.ManufacturerViewSet, basename="fleet-manufacturer")
router.register("models", views.ModelViewSet, basename="fleet-model")
router.register("chassis", chassis_views.ChassisViewSet, basename="fleet-chassis")
router.register("vehicles", views.VehicleViewSet, basename="fleet-vehicle")

urlpatterns = [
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
