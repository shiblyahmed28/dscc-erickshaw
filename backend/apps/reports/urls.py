"""Reports API (mounted at /api/v1/reports/)."""

from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("kpis/", views.KpisView.as_view(), name="reports-kpis"),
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
    path("zone/<str:code>/", views.ZonePageView.as_view(), name="reports-zone"),
    path("drilldown/<str:kpi>/", views.DrilldownView.as_view(), name="reports-drilldown"),
]
