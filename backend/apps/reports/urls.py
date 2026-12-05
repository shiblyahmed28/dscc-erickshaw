"""Reports API (mounted at /api/v1/reports/)."""

from django.urls import URLPattern, URLResolver, path

from . import module_views, views

urlpatterns: list[URLPattern | URLResolver] = [
    path("kpis/", views.KpisView.as_view(), name="reports-kpis"),
    path("modules/<str:module>/", module_views.ModuleSummaryView.as_view(), name="reports-module"),
    path("questions/", views.QuestionsView.as_view(), name="reports-questions"),
    path("map-summary/", views.MapSummaryView.as_view(), name="reports-map-summary"),
    path("trends/", views.TrendsView.as_view(), name="reports-trends"),
    path("map/heat/", views.MapHeatView.as_view(), name="reports-map-heat"),
    path("map/scans/", views.MapScansView.as_view(), name="reports-map-scans"),
    path("map/locate/", views.MapLocateView.as_view(), name="reports-map-locate"),
    path("activity/", views.ActivityView.as_view(), name="reports-activity"),
    path("pipeline/", views.PipelineView.as_view(), name="reports-pipeline"),
    path(
        "forms-outside-system/",
        views.FormsOutsideSystemView.as_view(),
        name="reports-forms-outside-system",
    ),
    path(
        "fixed/revenue-by-payee/",
        views.RevenueByPayeeReport.as_view(),
        name="reports-fixed-revenue-by-payee",
    ),
    # X5.5: the manufacturer's production against quota and the chassis ↔ registration list
    path(
        "fixed/manufacturer-production/",
        views.ManufacturerProductionReport.as_view(),
        name="reports-fixed-manufacturer-production",
    ),
    path(
        "fixed/chassis-registrations/",
        views.ChassisRegistrationsReport.as_view(),
        name="reports-fixed-chassis-registrations",
    ),
    # X8.1: the thirteen pre-built reports — the list and one report's run
    path(
        "fixed/reports/",
        views.FixedReportCatalogView.as_view(),
        name="reports-fixed-catalog",
    ),
    path(
        "fixed/reports/<str:key>/",
        views.FixedReportView.as_view(),
        name="reports-fixed-report",
    ),
    # X8.1: the export of a pre-built report
    path(
        "fixed/reports/<str:key>/export/",
        views.FixedExportCreate.as_view(),
        name="reports-fixed-export",
    ),
    path("zone/<str:code>/", views.ZonePageView.as_view(), name="reports-zone"),
    path("drilldown/<str:kpi>/", views.DrilldownView.as_view(), name="reports-drilldown"),
    # ------------------------------------------------------------------ saved report defs (W11.1)
    path("datasets/", views.DatasetList.as_view(), name="reports-datasets"),
    path("saved/", views.SavedDefinitionListCreate.as_view(), name="reports-saved-list-create"),
    path(
        "saved/<uuid:pk>/",
        views.SavedDefinitionDetail.as_view(),
        name="reports-saved-detail",
    ),
    path(
        "saved/<uuid:pk>/run/",
        views.SavedDefinitionRun.as_view(),
        name="reports-saved-run",
    ),
    path(
        "saved/<uuid:pk>/share/",
        views.SavedDefinitionShare.as_view(),
        name="reports-saved-share",
    ),
    # ------------------------------------------------------------------ exports (W11.1)
    path("exports/", views.ExportCreate.as_view(), name="reports-export-create"),
    path(
        "exports/<uuid:pk>/",
        views.ExportDetail.as_view(),
        name="reports-export-detail",
    ),
    path(
        "exports/<uuid:pk>/download/",
        views.ExportDownload.as_view(),
        name="reports-export-download",
    ),
]
