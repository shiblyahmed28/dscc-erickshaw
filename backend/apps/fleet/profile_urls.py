"""Profile routes: vehicle ones under ``/fleet/``, person ones under ``/person/`` (mounted by
``config/api_router.py`` before the apps' own routes)."""

from django.urls import path

from . import profile_views as v

fleet_patterns = [
    path("vehicles/<str:pk>/profile/", v.VehicleProfileView.as_view(), name="vehicle-profile"),
    path("vehicles/<str:pk>/timeline/", v.VehicleTimelineView.as_view(), name="vehicle-timeline"),
]
person_patterns = [
    path("owners/<str:pk>/summary/", v.OwnerSummaryView.as_view(), name="owner-summary"),
    path("drivers/<str:pk>/summary/", v.DriverSummaryView.as_view(), name="driver-summary"),
    path("persons/<str:pk>/timeline/", v.PersonTimelineView.as_view(), name="person-timeline"),
]
geo_patterns = [
    path("garages/<str:pk>/vehicles/", v.GarageVehiclesView.as_view(), name="garage-vehicles"),
]
