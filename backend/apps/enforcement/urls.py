"""Enforcement API URLs (W10.1): /api/v1/enforcement/"""

from django.urls import path

from . import views

urlpatterns = [
    path("offence-types/", views.OffenceTypeViewSet.as_view({"get": "list"}), name="offence-types"),
    path(
        "offence-types/<uuid:pk>/",
        views.OffenceTypeViewSet.as_view({"get": "retrieve"}),
        name="offence-type-detail",
    ),
    path("cases/", views.CaseViewSet.as_view({"get": "list", "post": "create"}), name="cases"),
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
    path("fines/pay/", views.FinePayView.as_view({"post": "create"}), name="fine-pay"),
    path(
        "accidents/",
        views.AccidentViewSet.as_view({"get": "list", "post": "create"}),
        name="accidents",
    ),
    path(
        "accidents/<uuid:pk>/",
        views.AccidentViewSet.as_view({"get": "retrieve"}),
        name="accident-detail",
    ),
]
