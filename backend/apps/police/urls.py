from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("divisions", views.DivisionViewSet, basename="police-division")
router.register("places", views.PlaceViewSet, basename="police-place")
router.register("slots", views.SlotViewSet, basename="police-slot")
router.register("bookings", views.BookingViewSet, basename="police-booking")
urlpatterns = router.urls
