"""Vehicles and registrations: manufacturers, models, ownership, registrations, QR, Blue Book,
driver assignments.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("manufacturers", views.ManufacturerViewSet, basename="fleet-manufacturer")
router.register("models", views.ModelViewSet, basename="fleet-model")
router.register("vehicles", views.VehicleViewSet, basename="fleet-vehicle")

urlpatterns = [path("", include(router.urls))]
