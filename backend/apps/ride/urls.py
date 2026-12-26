"""Ride API URLs: /api/v1/ride/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("admin/tariffs", views.TariffViewSet, basename="ride-tariff")
router.register("admin/places", views.PlaceViewSet, basename="ride-place")
router.register("admin/areas", views.AreaViewSet, basename="ride-area")

urlpatterns = [
    path("places/", views.RidePlacesView.as_view(), name="ride-places"),
    path("reverse/", views.RideReverseView.as_view(), name="ride-reverse"),
    path("quotes/", views.RideQuoteView.as_view(), name="ride-quotes"),
    *router.urls,
]
