from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("invoices", views.InvoiceViewSet, basename="finance-invoice")

urlpatterns = [
    path("fee-types/", views.FeeTypesView.as_view(), name="finance-fee-types"),
    path(
        "fee-types/versions/<uuid:pk>/",
        views.FeeVersionDetailView.as_view(),
        name="finance-fee-version",
    ),
    path(
        "fee-types/<str:code>/versions/",
        views.FeeVersionsView.as_view(),
        name="finance-fee-versions",
    ),
    path("fees/quote/", views.FeeQuoteView.as_view(), name="finance-fee-quote"),
    path("quote/", views.PriceQuoteView.as_view(), name="finance-quote"),
    path("tax/", views.TaxSettingView.as_view(), name="finance-tax"),
    path("tax/preview/", views.TaxPreviewView.as_view(), name="finance-tax-preview"),
    path(
        "tax/versions/<uuid:pk>/",
        views.TaxVersionDetailView.as_view(),
        name="finance-tax-version",
    ),
    path("", include(router.urls)),
]
