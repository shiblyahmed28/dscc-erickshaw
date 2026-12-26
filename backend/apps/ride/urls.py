"""Ride API URLs: /api/v1/ride/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import account_views, views

router = SimpleRouter()
router.register("admin/tariffs", views.TariffViewSet, basename="ride-tariff")
router.register("admin/places", views.PlaceViewSet, basename="ride-place")
router.register("admin/areas", views.AreaViewSet, basename="ride-area")
router.register("admin/drivers", account_views.DriverViewSet, basename="ride-driver")
router.register("admin/riders", account_views.RiderViewSet, basename="ride-rider")

urlpatterns = [
    path("auth/otp/start/", account_views.RideOtpStartView.as_view(), name="ride-otp-start"),
    path("auth/otp/verify/", account_views.RideOtpVerifyView.as_view(), name="ride-otp-verify"),
    path("auth/refresh/", account_views.RideRefreshView.as_view(), name="ride-refresh"),
    path("auth/logout/", account_views.RideLogoutView.as_view(), name="ride-logout"),
    path("me/", account_views.RideMeView.as_view(), name="ride-me"),
    path("me/emergency-contacts/", account_views.RideContactsView.as_view(), name="ride-contacts"),
    path(
        "me/emergency-contacts/<uuid:pk>/",
        account_views.RideContactView.as_view(),
        name="ride-contact",
    ),
    path("driver/status/", account_views.RideDriverStatusView.as_view(), name="ride-driver-status"),
    path(
        "driver/onboard/licence/",
        account_views.RideOnboardLicenceView.as_view(),
        name="ride-onboard-licence",
    ),
    path(
        "driver/onboard/licence/verify/",
        account_views.RideOnboardLicenceVerifyView.as_view(),
        name="ride-onboard-licence-verify",
    ),
    path(
        "driver/onboard/vehicle/",
        account_views.RideOnboardVehicleView.as_view(),
        name="ride-onboard-vehicle",
    ),
    path(
        "driver/onboard/vehicle/verify/",
        account_views.RideOnboardVehicleVerifyView.as_view(),
        name="ride-onboard-vehicle-verify",
    ),
    path(
        "admin/vehicles/<uuid:pk>/drivers/",
        account_views.VehicleRideDriversView.as_view(),
        name="ride-vehicle-drivers",
    ),
    path("places/", views.RidePlacesView.as_view(), name="ride-places"),
    path("reverse/", views.RideReverseView.as_view(), name="ride-reverse"),
    path("quotes/", views.RideQuoteView.as_view(), name="ride-quotes"),
    *router.urls,
]
