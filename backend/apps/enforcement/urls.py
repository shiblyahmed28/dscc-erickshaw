"""Enforcement API URLs (W10.1): /api/v1/enforcement/"""

from django.urls import path

from . import views

urlpatterns = [
    path(
        "offence-types/",
        views.OffenceTypeViewSet.as_view({"get": "list", "post": "create"}),
        name="offence-types",
    ),
    path(
        "offence-types/<uuid:pk>/",
        views.OffenceTypeViewSet.as_view({"get": "retrieve", "patch": "partial_update"}),
        name="offence-type-detail",
    ),
    path(
        "offence-types/<uuid:pk>/versions/",
        views.OffenceTypeViewSet.as_view({"get": "versions"}),
        name="offence-type-versions",
    ),
    path(
        "offence-types/<uuid:pk>/change-fine/",
        views.OffenceTypeViewSet.as_view({"post": "change_fine"}),
        name="offence-type-change-fine",
    ),
    path(
        "offence-types/<uuid:pk>/delete-fine/",
        views.OffenceTypeViewSet.as_view({"post": "delete_fine"}),
        name="offence-type-delete-fine",
    ),
    path("cases/", views.CaseViewSet.as_view({"get": "list", "post": "create"}), name="cases"),
    path("cases/file/", views.CaseViewSet.as_view({"post": "file_many"}), name="cases-file"),
    path(
        "cases/options/", views.CaseViewSet.as_view({"get": "filing_options"}), name="cases-options"
    ),
    path("cases/search/", views.CaseViewSet.as_view({"post": "search"}), name="cases-search"),
    path("cases/preview/", views.CaseViewSet.as_view({"post": "preview"}), name="cases-preview"),
    path(
        "cases/<uuid:pk>/",
        views.CaseViewSet.as_view({"get": "retrieve"}),
        name="case-detail",
    ),
    path(
        "cases/<uuid:pk>/settle/",
        views.CaseViewSet.as_view({"post": "settle"}),
        name="case-settle",
    ),
    path(
        "cases/<uuid:pk>/forward-to-court/",
        views.CaseViewSet.as_view({"post": "forward_to_court"}),
        name="case-forward-to-court",
    ),
    path(
        "cases/<uuid:pk>/withdraw/",
        views.CaseViewSet.as_view({"post": "withdraw"}),
        name="case-withdraw",
    ),
    path(
        "cases/<uuid:pk>/attach-evidence/",
        views.CaseViewSet.as_view({"post": "attach_evidence"}),
        name="case-attach-evidence",
    ),
    path("evidence/", views.EvidenceViewSet.as_view({"get": "list"}), name="evidence"),
    path(
        "evidence/<uuid:pk>/",
        views.EvidenceViewSet.as_view({"get": "retrieve"}),
        name="evidence-detail",
    ),
    path(
        "accidents/",
        views.AccidentViewSet.as_view({"get": "list", "post": "create"}),
        name="accidents",
    ),
    path(
        "accidents/options/",
        views.AccidentViewSet.as_view({"get": "filing_options"}),
        name="accidents-options",
    ),
    path(
        "accidents/search/",
        views.AccidentViewSet.as_view({"post": "search"}),
        name="accidents-search",
    ),
    path(
        "accidents/vehicle-info/",
        views.AccidentViewSet.as_view({"post": "vehicle_info"}),
        name="accidents-vehicle-info",
    ),
    path(
        "accidents/<uuid:pk>/",
        views.AccidentViewSet.as_view({"get": "retrieve"}),
        name="accident-detail",
    ),
    path(
        "accidents/<uuid:pk>/status/",
        views.AccidentViewSet.as_view({"post": "move"}),
        name="accident-status",
    ),
    path(
        "accidents/<uuid:pk>/attach-files/",
        views.AccidentViewSet.as_view({"post": "attach_files"}),
        name="accident-attach-files",
    ),
    path("history/", views.HistoryView.as_view(), name="history"),
]
