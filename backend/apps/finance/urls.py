from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import payment_views, views

router = SimpleRouter()
router.register("invoices", views.InvoiceViewSet, basename="finance-invoice")
router.register("mushak", views.MushakViewSet, basename="finance-mushak")
router.register("payments", payment_views.PaymentViewSet, basename="finance-payment")

urlpatterns = [
    path("channels/", payment_views.ChannelsView.as_view(), name="finance-channels"),
    path("payees/", payment_views.PayeesView.as_view(), name="finance-payees"),
    path(
        "invoices/<uuid:pk>/pay/",
        payment_views.InvoicePayView.as_view(),
        name="finance-invoice-pay",
    ),
    path(
        "receipts/<uuid:pk>/pdf/",
        payment_views.ReceiptPdfView.as_view(),
        name="finance-receipt-pdf",
    ),
    path(
        "callbacks/<str:channel>/",
        payment_views.PaymentCallbackView.as_view(),
        name="finance-callback",
    ),
    path("return/<str:channel>/", payment_views.BrowserReturnView.as_view(), name="finance-return"),
    path(
        "mock-gateway/checkout/<str:payment_no>/",
        payment_views.MockCheckoutView.as_view(),
        name="finance-mock-checkout",
    ),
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
    path("vat-summary/", views.VatSummaryView.as_view(), name="finance-vat-summary"),
    path("mushak-settings/", views.MushakSettingsView.as_view(), name="finance-mushak-settings"),
    path("tax/", views.TaxSettingView.as_view(), name="finance-tax"),
    path("tax/preview/", views.TaxPreviewView.as_view(), name="finance-tax-preview"),
    path(
        "tax/versions/<uuid:pk>/",
        views.TaxVersionDetailView.as_view(),
        name="finance-tax-version",
    ),
    path("", include(router.urls)),
]
