from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

# X10.1: SimpleRouter, not DefaultRouter: the browsable API root was open to any signed-in user
router = SimpleRouter()
router.register("divisions", views.DivisionViewSet, basename="police-division")
router.register("places", views.PlaceViewSet, basename="police-place")
router.register("slots", views.SlotViewSet, basename="police-slot")
router.register("bookings", views.BookingViewSet, basename="police-booking")
urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="police-dashboard"),
    path("map/", views.FleetMapView.as_view(), name="police-map"),
    *router.urls,
]
