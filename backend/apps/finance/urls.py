from django.urls import path

from . import views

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
]
