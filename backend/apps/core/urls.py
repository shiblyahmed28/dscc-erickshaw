from django.urls import path

from . import views

urlpatterns = [
    path("health/live/", views.LiveView.as_view(), name="health-live"),
    path("health/", views.HealthView.as_view(), name="health"),
    path("core/files/", views.FileUploadView.as_view(), name="core-file-upload"),
    path("core/files/<uuid:pk>/url/", views.FileUrlView.as_view(), name="core-file-url"),
    path("core/audit-logs/", views.AuditLogListView.as_view(), name="core-audit-list"),
    path("core/audit-logs/<int:pk>/", views.AuditLogDetailView.as_view(), name="core-audit-detail"),
]
