"""Reports API (mounted at /api/v1/reports/)."""

from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("kpis/", views.KpisView.as_view(), name="reports-kpis"),
    path("questions/", views.QuestionsView.as_view(), name="reports-questions"),
    path("map-summary/", views.MapSummaryView.as_view(), name="reports-map-summary"),
    path("trends/", views.TrendsView.as_view(), name="reports-trends"),
    path("drilldown/<str:kpi>/", views.DrilldownView.as_view(), name="reports-drilldown"),
]
