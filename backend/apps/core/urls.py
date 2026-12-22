from django.urls import path, register_converter

from . import config_views, settings_views, theme_views, views
from .converters import IsoDateConverter

register_converter(IsoDateConverter, "date")

urlpatterns = [
    path("core/appearance/", views.AppearanceView.as_view(), name="core-appearance"),
    path("core/appearance/themes/", theme_views.ThemesView.as_view(), name="core-themes"),
    path(
        "core/appearance/themes/<str:style>/draft/",
        theme_views.DraftView.as_view(),
        name="core-theme-draft",
    ),
    path(
        "core/appearance/themes/<str:style>/publish/",
        theme_views.PublishView.as_view(),
        name="core-theme-publish",
    ),
    path(
        "core/appearance/themes/<str:style>/history/",
        theme_views.HistoryView.as_view(),
        name="core-theme-history",
    ),
    path(
        "core/appearance/themes/<str:style>/restore/",
        theme_views.RestoreView.as_view(),
        name="core-theme-restore",
    ),
    path(
        "public/appearance.css",
        theme_views.AppearanceCssView.as_view(),
        name="public-appearance-css",
    ),
    path("core/city/", views.CityView.as_view(), name="core-city"),
    path("core/city/logo/", views.CityLogoView.as_view(), name="core-city-logo"),
    path("core/csp-headers/", views.CspHeadersView.as_view(), name="core-csp-headers"),
    path("core/csp-report/", views.CspReportView.as_view(), name="core-csp-report"),
    path("health/live/", views.LiveView.as_view(), name="health-live"),
    path("health/", views.HealthView.as_view(), name="health"),
    path("core/files/", views.FileUploadView.as_view(), name="core-file-upload"),
    path("core/files/<uuid:pk>/url/", views.FileUrlView.as_view(), name="core-file-url"),
    path("core/audit-logs/", views.AuditLogListView.as_view(), name="core-audit-list"),
    path("core/audit-logs/<int:pk>/", views.AuditLogDetailView.as_view(), name="core-audit-detail"),
    path("core/rules/", config_views.RulesListView.as_view(), name="core-rules"),
    path("core/rules/schemas/", config_views.RuleSchemasView.as_view(), name="core-rule-schemas"),
    path(
        "core/rules/versions/<uuid:pk>/",
        config_views.RuleVersionDetailView.as_view(),
        name="core-rule-version",
    ),
    path(
        "core/rules/<str:code>/history/",
        config_views.RuleHistoryView.as_view(),
        name="core-rule-history",
    ),
    path(
        "core/rules/<str:code>/versions/",
        config_views.RuleVersionsView.as_view(),
        name="core-rule-versions",
    ),
    path("core/settings/", settings_views.SettingsListView.as_view(), name="core-settings"),
    path(
        "core/settings/<str:key>/history/",
        settings_views.SettingHistoryView.as_view(),
        name="core-setting-history",
    ),
    path(
        "core/settings/<str:key>/versions/",
        settings_views.SettingVersionsView.as_view(),
        name="core-setting-versions",
    ),
    path("core/calendar/", config_views.CalendarYearView.as_view(), name="core-calendar"),
    path(
        "core/calendar/import/",
        config_views.CalendarImportView.as_view(),
        name="core-calendar-import",
    ),
    path(
        "core/calendar/working-days/",
        config_views.WorkingDaysView.as_view(),
        name="core-working-days",
    ),
    path(
        "core/calendar/<date:day>/",
        config_views.CalendarDayView.as_view(),
        name="core-calendar-day",
    ),
]
