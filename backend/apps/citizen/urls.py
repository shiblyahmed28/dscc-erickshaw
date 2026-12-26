"""Citizen-facing API routes (``/api/v1/citizen/``)."""

from django.urls import URLPattern, URLResolver, path

from apps.enforcement import citizen_views as case_views
from apps.licensing import views as licensing_views
from apps.manufacturing import views as manufacturing_views
from apps.workflow import licence_views

from . import payment_views, views

urlpatterns: list[URLPattern | URLResolver] = [
    path("me/", views.MeView.as_view(), name="citizen-me"),
    path("me/profile/", views.ProfileView.as_view(), name="citizen-profile"),
    path("applications/", views.ApplicationListView.as_view(), name="citizen-applications"),
    path(
        "applications/<str:pk>/", views.ApplicationDetailView.as_view(), name="citizen-application"
    ),
    path(
        "applications/<str:pk>/steps/<str:step>/",
        views.StepView.as_view(),
        name="citizen-application-step",
    ),
    path("applications/<str:pk>/basic/", views.BasicView.as_view(), name="citizen-basic"),
    path("applications/<str:pk>/submit/", views.ConfirmView.as_view(), name="citizen-submit"),
    path("applications/<str:pk>/withdraw/", views.WithdrawView.as_view(), name="citizen-withdraw"),
    path("applications/<str:pk>/form1/", views.Form1View.as_view(), name="citizen-form1"),
    path("home/", views.HomeView.as_view(), name="citizen-home"),
    path("my-applications/", views.MyApplicationsView.as_view(), name="citizen-my-applications"),
    path(
        "my-applications/<str:pk>/",
        views.MyApplicationView.as_view(),
        name="citizen-my-application",
    ),
    path(
        "my-applications/<str:pk>/booking/",
        views.MyApplicationBookingView.as_view(),
        name="citizen-my-application-booking",
    ),
    path(
        "my-applications/<str:pk>/form/", views.MyFormView.as_view(), name="citizen-my-form"
    ),  # M4.1
    path(
        "my-licence-forms/<str:pk>/",
        views.MyLicenceFormView.as_view(),
        name="citizen-my-licence-form",
    ),
    path("actions/", views.ActionsView.as_view(), name="citizen-actions"),
    path("applications/<str:pk>/timeline/", views.TimelineView.as_view(), name="citizen-timeline"),
    path("applications/<str:pk>/tracker/", views.TrackerView.as_view(), name="citizen-tracker"),
    path("applications/<str:pk>/booking/", views.BookingView.as_view(), name="citizen-booking"),
    path("applications/<str:pk>/form4/", views.Form4View.as_view(), name="citizen-form4"),
    path(
        "applications/<str:pk>/booking/cancel/",
        views.BookingCancelView.as_view(),
        name="citizen-booking-cancel",
    ),
    path(
        "applications/<str:pk>/mock-pay-form-fee/",
        views.MockPayView.as_view(),
        name="citizen-mock-pay",
    ),
    path(
        "applications/<str:pk>/clarifications/<str:cid>/answer/",
        views.ClarificationAnswerView.as_view(),
        name="citizen-clarification-answer",
    ),
    path(
        "applications/<str:pk>/documents/", views.AddDocumentView.as_view(), name="citizen-document"
    ),
    path("applications/<str:pk>/resubmit/", views.ResubmitView.as_view(), name="citizen-resubmit"),
    path(
        "applications/<str:pk>/inspection/",
        views.InspectionView.as_view(),
        name="citizen-inspection",
    ),
    path(
        "applications/<str:pk>/inspection/defect-notice/",
        views.DefectNoticeView.as_view(),
        name="citizen-defect-notice",
    ),
    path(
        "vehicles/<str:pk>/requests/",
        views.VehicleRequestView.as_view(),
        name="citizen-vehicle-request",
    ),
    path(
        "vehicles/<str:pk>/fitness-renewal/",
        views.VehicleFitnessRenewalView.as_view(),
        name="citizen-vehicle-fitness-renewal",
    ),
    path(
        "vehicles/<uuid:pk>/ride-drivers/",
        views.VehicleRideDriversView.as_view(),
        name="citizen-vehicle-ride-drivers",
    ),
    path(
        "vehicles/<uuid:pk>/ride-drivers/<uuid:link_id>/",
        views.VehicleRideDriverView.as_view(),
        name="citizen-vehicle-ride-driver",
    ),
    path(
        "vehicles/<uuid:pk>/drivers/",
        views.VehicleDriversView.as_view(),
        name="citizen-vehicle-drivers",
    ),
    path(
        "vehicles/<uuid:pk>/service-requests/",
        views.VehicleServiceRequestView.as_view(),
        name="citizen-vehicle-service-requests",
    ),
    # last of the vehicle routes: it catches any other second segment
    path(
        "vehicles/<str:pk>/<str:kind>/",
        views.VehicleDocumentView.as_view(),
        name="citizen-vehicle-document",
    ),
    path("applications/<str:pk>/appeal/", views.AppealView.as_view(), name="citizen-appeal"),
    path(
        "applications/<str:pk>/letters/<slug:kind>/",
        views.CitizenLetterView.as_view(),
        name="citizen-letter",
    ),
    path("invoices/", views.InvoicesView.as_view(), name="citizen-invoices"),
    path("dues/", views.DuesView.as_view(), name="citizen-dues"),
    path("invoices/<uuid:pk>/pdf/", views.InvoicePdfView.as_view(), name="citizen-invoice-pdf"),
    path(
        "invoices/<uuid:pk>/mushak/",
        views.InvoiceMushakView.as_view(),
        name="citizen-invoice-mushak",
    ),
    path(
        "invoices/<uuid:pk>/mock-pay/",
        views.InvoiceMockPayView.as_view(),
        name="citizen-invoice-mock-pay",
    ),
    path("pay/channels/", payment_views.PayChannelsView.as_view(), name="citizen-pay-channels"),
    path(
        "invoices/<uuid:pk>/pay/",
        payment_views.InvoicePayView.as_view(),
        name="citizen-invoice-pay",
    ),
    path(
        "invoices/<uuid:pk>/bank-deposit/",
        payment_views.InvoiceBankDepositView.as_view(),
        name="citizen-invoice-bank-deposit",
    ),
    path("payments/", payment_views.PaymentsView.as_view(), name="citizen-payments"),
    path(
        "payments/<str:payment_no>/",
        payment_views.PaymentStatusView.as_view(),
        name="citizen-payment-status",
    ),
    path(
        "payments/<str:payment_no>/receipt/",
        payment_views.PaymentReceiptView.as_view(),
        name="citizen-payment-receipt",
    ),
    path("notifications/", views.NotificationsView.as_view(), name="citizen-notifications"),
    path(
        "notifications/<str:pk>/read/",
        views.NotificationReadView.as_view(),
        name="citizen-notification-read",
    ),
    path("vehicles/", views.VehicleListView.as_view(), name="citizen-vehicles"),
    path("garages/approved/", views.ApprovedGaragesView.as_view(), name="citizen-garages"),
    path("zones/", views.ZonesView.as_view(), name="citizen-zones"),
    path("models/", views.ModelsView.as_view(), name="citizen-models"),
    path("wards/", views.WardsView.as_view(), name="citizen-wards"),
    path("chassis/", views.ChassisLookupView.as_view(), name="citizen-chassis"),
    path("chassis-policy/", views.ChassisPolicyView.as_view(), name="citizen-chassis-policy"),
    path("files/", views.FileUploadView.as_view(), name="citizen-files"),
    # X3.2: licence applications (own only; fee first)
    path(
        "licence-applications/",
        licence_views.CitizenLicenceApplicationsView.as_view(),
        name="citizen-licence-applications",
    ),
    path(
        "licence-applications/<str:pk>/",
        licence_views.CitizenLicenceApplicationView.as_view(),
        name="citizen-licence-application",
    ),
    path(
        "licence-applications/<str:pk>/form/",
        licence_views.CitizenLicenceFormView.as_view(),
        name="citizen-licence-application-form",
    ),
    path(
        "licence-applications/<str:pk>/documents/",
        licence_views.CitizenLicenceDocumentsView.as_view(),
        name="citizen-licence-application-documents",
    ),
    path(
        "licence-applications/<str:pk>/submit/",
        licence_views.CitizenLicenceSubmitView.as_view(),
        name="citizen-licence-application-submit",
    ),
    path(
        "licence-applications/<str:pk>/withdraw/",
        licence_views.CitizenLicenceWithdrawView.as_view(),
        name="citizen-licence-application-withdraw",
    ),
    # X5.1: what the manufacturer application form offers (speedometers, limits)
    path(
        "manufacturer-options/",
        manufacturing_views.CitizenManufacturerOptionsView.as_view(),
        name="citizen-manufacturer-options",
    ),
    # X3.1: "আমার লাইসেন্স" (own licences only)
    path("my-payments/", payment_views.MyPaymentsView.as_view(), name="citizen-my-payments"),
    path(
        "my-payments/bills/<uuid:pk>/", payment_views.MyBillView.as_view(), name="citizen-my-bill"
    ),
    path(
        "my-payments/bills/<uuid:pk>/pdf/",
        payment_views.MyInvoiceView.as_view(),
        name="citizen-my-bill-pdf",
    ),
    path(
        "my-payments/<str:payment_no>/",
        payment_views.MyPaymentView.as_view(),
        name="citizen-my-payment",
    ),
    path(
        "my-payments/<str:payment_no>/receipt/",
        payment_views.MyReceiptView.as_view(),
        name="citizen-my-receipt",
    ),
    path("mine/", views.MineView.as_view(), name="citizen-mine"),  # M4.3
    path(
        "mine/vehicles/<str:pk>/<str:kind>/",
        views.MineVehiclePaperView.as_view(),
        name="citizen-mine-vehicle-paper",
    ),
    path(
        "mine/licences/<str:pk>/pdf/",
        views.MineLicencePdfView.as_view(),
        name="citizen-mine-licence-pdf",
    ),
    path("my-files/<uuid:pk>/", payment_views.MyFileView.as_view(), name="citizen-my-file"),
    path("cases/", case_views.CitizenCasesView.as_view(), name="citizen-cases"),  # X4.1
    path("licences/", licensing_views.CitizenLicencesView.as_view(), name="citizen-licences"),
    path(
        "licences/<str:pk>/pdf/",
        licensing_views.CitizenLicencePdfView.as_view(),
        name="citizen-licence-pdf",
    ),
]
