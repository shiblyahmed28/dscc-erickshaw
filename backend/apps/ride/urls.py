"""Ride API URLs: /api/v1/ride/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import account_views, trip_views, trips, views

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
    path("now/", trip_views.RideNowView.as_view(), name="ride-now"),
    path("trips/", trip_views.RideTripsView.as_view(), name="ride-trips"),
    path("trips/<uuid:pk>/", trip_views.RideTripView.as_view(), name="ride-trip"),
    path(
        "trips/<uuid:pk>/cancel/", trip_views.RideTripCancelView.as_view(), name="ride-trip-cancel"
    ),
    path("driver/online/", trip_views.RideOnlineView.as_view(), name="ride-online"),
    path("driver/offline/", trip_views.RideOfflineView.as_view(), name="ride-offline"),
    path("driver/location/", trip_views.RideLocationView.as_view(), name="ride-location"),
    path("driver/offers/", trip_views.RideOffersView.as_view(), name="ride-offers"),
    path(
        "driver/offers/<uuid:pk>/accept/",
        trip_views.RideOfferAcceptView.as_view(),
        name="ride-offer-accept",
    ),
    path(
        "driver/offers/<uuid:pk>/decline/",
        trip_views.RideOfferDeclineView.as_view(),
        name="ride-offer-decline",
    ),
    path("driver/trips/", trip_views.RideDrivesView.as_view(), name="ride-drives"),
    path("driver/trips/<uuid:pk>/", trip_views.RideDriveView.as_view(), name="ride-drive"),
    path(
        "driver/trips/<uuid:pk>/coming/",
        trip_views.RideDriveStepView.as_view(do=staticmethod(trips.coming)),
        name="ride-drive-coming",
    ),
    path(
        "driver/trips/<uuid:pk>/arrived/",
        trip_views.RideDriveStepView.as_view(do=staticmethod(trips.arrived)),
        name="ride-drive-arrived",
    ),
    path(
        "driver/trips/<uuid:pk>/end/",
        trip_views.RideDriveStepView.as_view(do=staticmethod(trips.end)),
        name="ride-drive-end",
    ),
    path(
        "driver/trips/<uuid:pk>/collected/",
        trip_views.RideDriveStepView.as_view(do=staticmethod(trips.collected)),
        name="ride-drive-collected",
    ),
    path(
        "driver/trips/<uuid:pk>/start/",
        trip_views.RideDriveStartView.as_view(),
        name="ride-drive-start",
    ),
    path(
        "driver/trips/<uuid:pk>/cancel/",
        trip_views.RideDriveCancelView.as_view(),
        name="ride-drive-cancel",
    ),
    path("driver/prebookings/", trip_views.RideBookingsView.as_view(), name="ride-bookings"),
    path(
        "driver/prebookings/<uuid:pk>/claim/",
        trip_views.RideBookingClaimView.as_view(),
        name="ride-booking-claim",
    ),
    path(
        "driver/prebookings/<uuid:pk>/release/",
        trip_views.RideBookingReleaseView.as_view(),
        name="ride-booking-release",
    ),
    path(
        "admin/trips/<uuid:pk>/cancel/",
        trip_views.RideOfficeCancelView.as_view(),
        name="ride-office-cancel",
    ),
    path("places/", views.RidePlacesView.as_view(), name="ride-places"),
    path("reverse/", views.RideReverseView.as_view(), name="ride-reverse"),
    path("quotes/", views.RideQuoteView.as_view(), name="ride-quotes"),
    *router.urls,
]
