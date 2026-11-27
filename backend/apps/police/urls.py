from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("divisions", views.DivisionViewSet, basename="police-division")
router.register("places", views.PlaceViewSet, basename="police-place")
router.register("slots", views.SlotViewSet, basename="police-slot")
router.register("bookings", views.BookingViewSet, basename="police-booking")
urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="police-dashboard"),
    path("map/", views.FleetMapView.as_view(), name="police-map"),
    *router.urls,
]
