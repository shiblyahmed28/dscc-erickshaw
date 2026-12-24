"""Reports API (docs/API.md `reports`). Dashboard endpoints need `page.dashboard`; a drill-down
needs the page permission of the list it opens. Every answer is scoped to the caller."""

from decimal import Decimal
from typing import Any, cast

from django.db.models import Q, QuerySet
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, user_has_permission
from apps.core.storage import presign_get
from apps.fleet.models import Manufacturer
from apps.geo.models import OpZone
from apps.iam.models import User, organisation_kind_of
from apps.iam.selectors import is_super_admin

from . import (
    cache,
    catalogue,
    dashboard,
    datasets,
    filters,
    labels,
    revenue,
    selectors,
    services,
    values,
)
from . import map as map_reads
from .enums import ExportStatus
from .models import ReportDefinition, ReportExport
from .scope import DASHBOARD, zone_scope
from .serializers import (
    DatasetSerializer,
    DownloadLinkSerializer,
    ExportInputSerializer,
    ExportSerializer,
    FilterParams,
    FixedExportInputSerializer,
    FixedReportCatalogSerializer,
    FixedReportSerializer,
    ReportDefinitionInputSerializer,
    ReportDefinitionSerializer,
    ReportRunSerializer,
    TrendParams,
)


def _user(request: Request) -> User:
    return cast(User, request.user)


def _filters(request: Request) -> filters.Filters:
    try:
        return filters.parse(request.query_params)
    except ValueError as exc:
        raise ValidationError({"detail": f"invalid {exc}"}) from exc


#: the report builder: the Reports page (a custom role) or the dashboard (police and maker roles,
#: which read their datasets without that page)
BUILDER = ("page.reports", "page.dashboard")


class CityStaffOnly(BasePermission):
    """The dashboard counts the whole city: a manufacturer's user never reads it, whatever a
    role of theirs grants (ADR-X85)."""

    def has_permission(self, request: Request, view: Any) -> bool:
        user = _user(request)
        return organisation_kind_of(user) != "MANUFACTURER" or is_super_admin(user)


class _Dashboard(APIView):
    permission_classes = [HasPermission, CityStaffOnly]
    permission_map = {"get": DASHBOARD}


class KpisView(_Dashboard):
    @extend_schema(parameters=[FilterParams], responses={200: dict})
    def get(self, request: Request) -> Response:
        f = _filters(request)
        return Response(
            cache.cached(_user(request), "kpis", f.key(), lambda: selectors.kpis(_user(request), f))
        )


class QuestionsView(_Dashboard):
    @extend_schema(parameters=[FilterParams], responses={200: dict})
    def get(self, request: Request) -> Response:
        f = _filters(request)
        return Response(
            cache.cached(
                _user(request),
                "questions",
                f.key(),
                lambda: selectors.answer_questions(_user(request), f),
            )
        )


class MapSummaryView(_Dashboard):
    @extend_schema(parameters=[FilterParams], responses={200: dict})
    def get(self, request: Request) -> Response:
        f = _filters(request)
        return Response(
            cache.cached(
                _user(request), "map", f.key(), lambda: selectors.map_summary(_user(request), f)
            )
        )


class TrendsView(_Dashboard):
    @extend_schema(parameters=[TrendParams], responses={200: dict})
    def get(self, request: Request) -> Response:
        f = _filters(request)
        metric = request.query_params.get("metric", "")
        group = request.query_params.get("group", "day")
        if metric not in selectors.METRICS or group not in ("day", "month"):
            raise ValidationError(
                {"detail": "metric must be one of " + ", ".join(selectors.METRICS)}
            )
        if metric == "revenue" and not selectors.can_see_revenue(_user(request)):
            raise PermissionDenied()
        return Response(
            cache.cached(
                _user(request),
                "trends",
                f"{metric}|{group}|{f.key()}",
                lambda: selectors.trends(_user(request), metric, f, group),
            )
        )


class DrilldownView(GenericAPIView):
    """``GET /reports/drilldown/{kpi}/``: the rows behind a KPI, paginated, same filters."""

    permission_classes = [HasPermission, CityStaffOnly]
    permission_map = {"get": DASHBOARD}

    @extend_schema(
        parameters=[FilterParams, OpenApiParameter("reason", str, required=False)],
        responses={200: dict},
    )
    def get(self, request: Request, kpi: str) -> Response:
        if kpi not in selectors.DRILLDOWNS:
            raise NotFound()
        user = _user(request)
        if not user_has_permission(user, selectors.DRILLDOWN_PERMISSION[kpi]):
            raise PermissionDenied()
        f = _filters(request)
        qs = selectors.drilldown(user, kpi, f, dict(request.query_params.items()))
        page = self.paginate_queryset(qs)
        data: list[Any] = selectors.rows(kpi, list(page if page is not None else qs[:100]))
        return self.get_paginated_response(data)

    def get_queryset(self) -> Any:  # pragma: no cover - pagination needs the attribute
        return []


class ActivityView(_Dashboard):
    """``GET /reports/activity/``: recent alerts and events in the user's scope."""

    @extend_schema(parameters=[FilterParams], responses={200: dict})
    def get(self, request: Request) -> Response:
        f = _filters(request)
        before = request.query_params.get("before")
        try:
            cursor = int(before) if before else None
            limit = min(int(request.query_params.get("limit", 20)), 50)
        except ValueError as exc:
            raise ValidationError({"detail": "invalid cursor"}) from exc
        return Response(dashboard.activity(_user(request), f, before=cursor, limit=limit))


class PipelineView(_Dashboard):
    @extend_schema(
        parameters=[
            FilterParams,
            OpenApiParameter("service", str, description="application type for the transit line"),
        ],
        responses={200: dict},
    )
    def get(self, request: Request) -> Response:
        f = _filters(request)
        service = request.query_params.get("service", "")[:20]
        return Response(
            cache.cached(
                _user(request),
                "pipeline",
                f"{f.key()}|{service}",
                lambda: dashboard.pipeline(_user(request), f, service),
            )
        )


class ZonePageView(APIView):
    """``GET /reports/zone/{code}/``: one zone's KPIs, wards and top garages."""

    permission_classes = [HasPermission]
    permission_map = {"get": "page.zone_dashboard"}

    @extend_schema(parameters=[FilterParams], responses={200: dict})
    def get(self, request: Request, code: str) -> Response:
        zone = OpZone.objects.filter(code=code, is_active=True).first()
        allowed = zone_scope(_user(request), "page.zone_dashboard")
        if zone is None or (allowed is not None and str(zone.pk) not in allowed):
            raise NotFound()
        f = _filters(request)
        return Response(
            cache.cached(
                _user(request),
                "zone",
                f"{code}|{f.key()}",
                lambda: dashboard.zone_page(_user(request), zone, f),
            )
        )


class _MapView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": "page.map"}


def _window(request: Request) -> str:
    window = request.query_params.get("window", "observed")
    if window not in map_reads.WINDOWS:
        raise ValidationError({"window": ", ".join(map_reads.WINDOWS)})
    return window


class MapHeatView(_MapView):
    """``GET /reports/map/heat/``: where e-rickshaws were observed, as grid cells."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        try:
            zoom = int(request.query_params.get("zoom", 12))
        except ValueError as exc:
            raise ValidationError({"zoom": "integer"}) from exc
        user = _user(request)
        key = f"{_window(request)}|{request.query_params.get('bbox', '')}|{zoom}"
        return Response(
            cache.cached(
                user,
                "map-heat",
                key,
                lambda: {
                    "cells": map_reads.heat(
                        user, _window(request), request.query_params.get("bbox"), zoom
                    )
                },
            )
        )


class MapScansView(_MapView):
    """``GET /reports/map/scans/``: the newest scan points (plate, result, age; no person data)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        user = _user(request)
        window = request.query_params.get("window", "24h")
        if window not in map_reads.WINDOWS:
            raise ValidationError({"window": ", ".join(map_reads.WINDOWS)})
        return Response(
            {"results": map_reads.scan_points(user, window, request.query_params.get("bbox"))}
        )


class MapLocateView(_MapView):
    """``GET /reports/map/locate/?plate=``: the garage and zone of a plate, bn or en."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        plate = request.query_params.get("plate", "").strip()
        if len(plate) < 2:
            raise ValidationError({"plate": "at least two characters"})
        found = map_reads.locate(_user(request), plate)
        if found is None:
            raise NotFound()
        return Response(found)


class FormsOutsideSystemView(GenericAPIView):
    """``GET /reports/forms-outside-system/``: paper forms marked paid by an officer (W5.2), with
    the remark, who marked them and the application number issued. Scoped to the caller."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("report.operations", "form.mark_legacy_paid")}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.workflow import forms

        user = _user(request)
        if organisation_kind_of(user) != "DSCC" and not is_super_admin(user):
            raise PermissionDenied()
        qs = forms.outside_system_rows(user)
        page = self.paginate_queryset(qs)
        rows = [forms.outside_system_row(p) for p in (page if page is not None else qs[:100])]
        return self.get_paginated_response(rows)

    def get_queryset(self) -> Any:  # pragma: no cover - pagination needs the attribute
        return []


class RevenueByPayeeReport(_Dashboard):
    """Fixed revenue report, grouped by payee and channel with refunds netted."""

    @extend_schema(parameters=[FilterParams], responses={200: dict})
    def get(self, request: Request) -> Response:
        user = _user(request)
        if not selectors.can_see_revenue(user):
            raise PermissionDenied()
        f = _filters(request)
        rows = revenue.by_payee_channel(user, f)
        totals = {
            key: f"{sum((Decimal(row[key]) for row in rows), Decimal('0')):.2f}"
            for key in ("gross", "refunded", "net")
        }
        return Response({"rows": rows, "totals": totals})


class ManufacturerProductionReport(APIView):
    """X5.5: production against quota, one row per (manufacturer, model).

    The quota numbers come from the MODEL licence; the chassis counts come from the chassis rows
    (ADR-X46). A model without a licence still appears, with an empty quota.

    The DSCC sees every manufacturer and a manufacturer sees only its own rows; nobody else sees
    this report at all, because the rows carry the NIDs (ADR-X49)."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("report.operations", "page.manufacturer")}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.manufacturing import selectors as manufacturing

        user = _user(request)
        makers = manufacturing_makers(user)
        rows = manufacturing.model_production(makers)
        totals = {
            "quota_total": sum(row["quota_total"] or 0 for row in rows),
            "quota_used": sum(row["quota_used"] or 0 for row in rows),
            "quota_remaining": sum(row["quota_remaining"] or 0 for row in rows),
            "chassis_created": sum(row["chassis_created"] for row in rows),
            "chassis_approved": sum(row["chassis_approved"] for row in rows),
            "chassis_sold": sum(row["chassis_sold"] for row in rows),
            "chassis_registered": sum(row["chassis_registered"] for row in rows),
            "chassis_frozen": sum(row["chassis_frozen"] for row in rows),
        }
        # the same bound the builder's run has: the totals count every row, the list is cut
        return Response(
            {
                "rows": rows[: datasets.RUN_MAX_ROWS],
                "totals": totals,
                "truncated": len(rows) > datasets.RUN_MAX_ROWS,
            }
        )


class ChassisRegistrationsReport(APIView):
    """X5.5: which registration number went to which chassis.

    The same audience as the production report (ADR-X49): the rows carry the owner's and the
    buyer's NID in full."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("report.operations", "page.manufacturer")}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.manufacturing import selectors as manufacturing

        user = _user(request)
        rows = manufacturing.chassis_registrations(manufacturing_makers(user))
        return Response(
            {
                "rows": rows[: datasets.RUN_MAX_ROWS],
                "totals": {"row_count": len(rows)},
                "truncated": len(rows) > datasets.RUN_MAX_ROWS,
            }
        )


def manufacturing_makers(user: User) -> QuerySet[Manufacturer]:
    """The manufacturers a caller may see in the X5.5 reports: DSCC staff see every manufacturer
    (scoped by their manufacturer scope), a manufacturer only its own.

    Only these two audiences may read the reports (the X5.5 prompt: "DSCC, all manufacturers;
    manufacturer, own only"). ``report.operations`` is a generic "run fleet and zone reports"
    permission that the Police roles also hold, so holding it is not enough: a caller outside the
    DSCC and MANUFACTURER organisations gets no row at all. The rows carry the owner's and the
    buyer's NID in full, so the audience is a scope question, not a menu question."""
    kind = organisation_kind_of(user)
    if kind == "MANUFACTURER":
        if user.organisation_id is None:
            return Manufacturer.objects.none()
        return Manufacturer.objects.filter(organisation_id=user.organisation_id)
    if kind != "DSCC" and not is_super_admin(user):
        return Manufacturer.objects.none()
    return datasets._makers_of(user, {})


# ------------------------------------------------------------------ the thirteen fixed reports


class FixedReportCatalogView(APIView):
    """``GET /reports/fixed/``: the thirteen pre-built reports the caller may run.

    The list is **scoped**: a report whose permission the caller does not hold is not in the
    list at all, so the menu and the endpoint cannot offer something that would be refused."""

    permission_classes = [HasPermission]
    permission_map = {"get": "page.reports"}

    @extend_schema(responses={200: FixedReportCatalogSerializer})
    def get(self, request: Request) -> Response:
        return Response({"reports": catalogue.catalogue(_user(request))})


class FixedReportView(APIView):
    """``GET /reports/fixed/{key}/``: run one pre-built report.

    The report's own permission opens it — not the dashboard's — so a report with money in it
    needs the revenue permission and a report with NIDs in it needs the audience of ADR-X49."""

    permission_classes = [HasPermission]
    permission_map = {"get": "page.reports"}

    @extend_schema(parameters=[FilterParams], responses={200: FixedReportSerializer})
    def get(self, request: Request, key: str) -> Response:
        spec = catalogue.get_report(key)
        if spec is None:
            raise NotFound()
        user = _user(request)
        if not spec.may_run(user):
            raise PermissionDenied()
        f = _filters(request)
        result = catalogue.run(key, user, f)
        result["title_bn"] = spec.title_bn
        result["title_en"] = spec.title_en
        result["filters"] = f.as_dict()
        result["value_labels"] = values.value_labels(result["rows"])
        result["column_labels"] = {
            name: labels.label(name) for name in (*result["columns"], *result["totals"])
        }
        return Response(result)


# ------------------------------------------------------------------ saved report defs (W11.1)


def _definition_queryset(user: User) -> QuerySet[ReportDefinition]:
    """Own and shared definitions, limited to the caller's organisation."""
    if user.organisation_id is None:
        return ReportDefinition.objects.none()
    qs = ReportDefinition.objects.filter(organisation_id=user.organisation_id)
    datasets_available = [item["id"] for item in datasets.accessible_registry(user)]
    return qs.filter(Q(created_by=user) | Q(is_shared=True)).filter(dataset__in=datasets_available)


def _can_access_definition(user: User, definition: ReportDefinition) -> bool:
    if definition.organisation_id != user.organisation_id:
        return False
    return datasets.can_access_dataset(user, definition.dataset) and (
        definition.is_shared or definition.created_by_id == user.pk
    )


def _may_read_export(user: User, export: ReportExport) -> bool:
    """May the caller read this export row?

    A saved definition's export needs the dataset's access; a pre-built report's export needs the
    **report's own** permission — so a caller who lost the revenue permission cannot still
    download a revenue export they queued earlier."""
    if export.definition is not None:
        return datasets.can_access_dataset(user, export.definition.dataset)
    if export.report_key:
        spec = catalogue.get_report(export.report_key)
        return spec is not None and spec.may_run(user)
    return False


def _definition_audit_data(definition: ReportDefinition) -> dict[str, Any]:
    return {
        "name_bn": definition.name_bn,
        "name_en": definition.name_en,
        "dataset": definition.dataset,
        "columns": definition.columns,
        "filters": definition.filters,
        "period": definition.period,
        "is_shared": definition.is_shared,
    }


class DatasetList(APIView):
    """Metadata for the report builder's dataset and column whitelist."""

    permission_classes = [HasPermission]
    permission_map = {"get": BUILDER}

    @extend_schema(responses={200: DatasetSerializer(many=True)})
    def get(self, request: Request) -> Response:
        return Response(datasets.accessible_registry(_user(request)))


class SavedDefinitionListCreate(APIView):
    """List the caller's saved report definitions or create one."""

    permission_classes = [HasPermission]
    permission_map = {"get": BUILDER, "post": BUILDER}

    @extend_schema(
        request=ReportDefinitionInputSerializer,
        responses={201: ReportDefinitionSerializer},
    )
    def post(self, request: Request) -> Response:
        actor = _user(request)
        ser = ReportDefinitionInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if not datasets.can_access_dataset(actor, d["dataset"]):
            raise PermissionDenied()
        if actor.organisation is None:
            raise PermissionDenied()
        definition = ReportDefinition(
            name_bn=d["name_bn"],
            name_en=d["name_en"],
            dataset=d["dataset"],
            columns=d.get("columns") or list(datasets.column_ids(d["dataset"])),
            filters=d.get("filters") or {},
            period=d.get("period") or {},
            created_by=actor,
            organisation=actor.organisation,
        )
        definition.stamp(actor)
        definition.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="reports.definition",
            entity_id=definition.pk,
            after=_definition_audit_data(definition),
            request=request,
        )
        return Response(ReportDefinitionSerializer(definition).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: ReportDefinitionSerializer(many=True)})
    def get(self, request: Request) -> Response:
        qs = _definition_queryset(_user(request)).order_by("-created_at")
        return Response(ReportDefinitionSerializer(qs, many=True).data)


class SavedDefinitionDetail(APIView):
    """Get, update or delete one saved definition."""

    permission_classes = [HasPermission]
    permission_map = {
        "get": BUILDER,
        "patch": BUILDER,
        "delete": BUILDER,
    }

    def _get(self, request: Request, pk: Any) -> ReportDefinition:
        actor = _user(request)
        definition = _definition_queryset(actor).filter(pk=pk).first()
        if definition is None or not _can_access_definition(actor, definition):
            raise NotFound()
        return definition

    serializer_class = ReportDefinitionSerializer

    @extend_schema(responses={200: ReportDefinitionSerializer})
    def get(self, request: Request, pk: Any) -> Response:
        return Response(ReportDefinitionSerializer(self._get(request, pk)).data)

    @extend_schema(
        request=ReportDefinitionInputSerializer,
        responses={200: ReportDefinitionSerializer},
    )
    def patch(self, request: Request, pk: Any) -> Response:
        actor = _user(request)
        definition = self._get(request, pk)
        if definition.created_by_id != actor.pk:
            raise PermissionDenied()
        before = _definition_audit_data(definition)
        ser = ReportDefinitionInputSerializer(
            data=request.data, partial=True, context={"dataset": definition.dataset}
        )
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if not datasets.can_access_dataset(actor, d.get("dataset", definition.dataset)):
            raise PermissionDenied()
        for field in ("name_bn", "name_en", "dataset", "columns", "filters", "period"):
            if field in d:
                setattr(definition, field, d[field])
        if "dataset" in d and not d.get("columns"):
            definition.columns = list(datasets.column_ids(d["dataset"]))
        definition.stamp(actor)
        definition.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="reports.definition",
            entity_id=definition.pk,
            before=before,
            after=_definition_audit_data(definition),
            request=request,
        )
        return Response(ReportDefinitionSerializer(definition).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request: Request, pk: Any) -> Response:
        actor = _user(request)
        definition = self._get(request, pk)
        if definition.created_by_id != actor.pk:
            raise PermissionDenied()
        if definition.exports.filter(status=ExportStatus.PENDING).exists():
            raise ValidationError({"detail": "Cannot delete while an export is pending"})
        for export in definition.exports.exclude(definition__isnull=True):
            before_export = {"definition_id": str(definition.pk)}
            export.definition = None
            export.stamp(actor)
            export.save(update_fields=["definition", "updated_at", "updated_by"])
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity="reports.export",
                entity_id=export.pk,
                before=before_export,
                after={"definition_id": None},
                request=request,
            )
        before = _definition_audit_data(definition)
        audit.record(
            actor=actor,
            action=AuditAction.DELETE,
            entity="reports.definition",
            entity_id=definition.pk,
            before=before,
            request=request,
        )
        definition.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SavedDefinitionRun(APIView):
    """Run a saved definition and return the rows (the first ``RUN_MAX_ROWS``; the totals count
    every row)."""

    serializer_class = ReportRunSerializer
    permission_classes = [HasPermission]
    permission_map = {"post": BUILDER}

    @extend_schema(request=None, responses={200: ReportRunSerializer})
    def post(self, request: Request, pk: Any) -> Response:
        actor = _user(request)
        definition = _definition_queryset(actor).filter(pk=pk).first()
        if definition is None:
            raise NotFound()
        if not _can_access_definition(actor, definition):
            raise NotFound()
        rows = datasets.run_definition(
            {
                "dataset": definition.dataset,
                "columns": definition.columns or list(datasets.column_ids(definition.dataset)),
                "filters": definition.filters or {},
                "period": definition.period or {},
            },
            actor,
        )
        return Response(
            ReportRunSerializer(
                {
                    "dataset": definition.dataset,
                    "columns": definition.columns or list(datasets.column_ids(definition.dataset)),
                    "rows": rows[: datasets.RUN_MAX_ROWS],
                    "totals": datasets.totals(rows),
                    "truncated": len(rows) > datasets.RUN_MAX_ROWS,
                }
            ).data
        )


class SavedDefinitionShare(APIView):
    """Toggle the shared flag on a saved definition."""

    serializer_class = ReportDefinitionSerializer
    permission_classes = [HasPermission]
    permission_map = {"post": BUILDER}

    @extend_schema(request=None, responses={200: ReportDefinitionSerializer})
    def post(self: Any, request: Request, pk: Any) -> Response:
        actor = _user(request)
        definition = _definition_queryset(actor).filter(pk=pk).first()
        if definition is None:
            raise NotFound()
        if definition.created_by_id != actor.pk:
            raise PermissionDenied()
        definition.is_shared = not definition.is_shared
        definition.stamp(actor)
        definition.save(update_fields=["is_shared", "updated_at", "updated_by"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="reports.definition",
            entity_id=definition.pk,
            before={"is_shared": not definition.is_shared},
            after={"is_shared": definition.is_shared},
            request=request,
        )
        return Response(ReportDefinitionSerializer(definition).data)


# ------------------------------------------------------------------ exports (W11.1)


class ExportCreate(APIView):
    """Create (queue) an export for a saved definition."""

    permission_classes = [HasPermission]
    permission_map = {"post": "report.export"}

    @extend_schema(request=ExportInputSerializer, responses={201: ExportSerializer})
    def post(self, request: Request) -> Response:
        actor = _user(request)
        ser = ExportInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        definition = _definition_queryset(actor).filter(pk=d["definition_id"]).first()
        if definition is None:
            raise NotFound()
        if not _can_access_definition(actor, definition):
            raise NotFound()
        export = services.create_export(
            definition_id=definition.pk,
            actor=actor,
            fmt=d["format"],
            request=request,
        )
        return Response(ExportSerializer(export).data, status=status.HTTP_201_CREATED)


class FixedExportCreate(APIView):
    """X8.1: queue an export of one of the thirteen pre-built reports.

    The report's **own** permission opens the export, not just ``report.export`` — a report with
    money in it needs the revenue permission here too, or a caller could export what they may
    not see."""

    permission_classes = [HasPermission]
    permission_map = {"post": "report.export"}

    @extend_schema(request=FixedExportInputSerializer, responses={201: ExportSerializer})
    def post(self, request: Request, key: str) -> Response:
        actor = _user(request)
        spec = catalogue.get_report(key)
        if spec is None:
            raise NotFound()
        if not spec.may_run(actor):
            raise PermissionDenied()
        ser = FixedExportInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        export = services.create_fixed_export(
            report_key=spec.key,
            actor=actor,
            fmt=d["format"],
            filters=d.get("filters") or {},
            request=request,
        )
        return Response(ExportSerializer(export).data, status=status.HTTP_201_CREATED)


class ExportDetail(APIView):
    """Get the status of an export."""

    permission_classes = [HasPermission]
    permission_map = {"get": "report.export"}

    @extend_schema(responses={200: ExportSerializer})
    def get(self: Any, request: Request, pk: Any) -> Response:
        actor = _user(request)
        export = (
            ReportExport.objects.select_related("definition")
            .filter(created_by=actor, pk=pk)
            .first()
        )
        if export is None or not _may_read_export(actor, export):
            raise NotFound()
        return Response(ExportSerializer(export).data)


class ExportDownload(APIView):
    """Download an export file via a short-lived presigned URL."""

    serializer_class = DownloadLinkSerializer
    permission_classes = [HasPermission]
    permission_map = {"get": "report.export"}

    @extend_schema(responses={200: DownloadLinkSerializer})
    def get(self: Any, request: Request, pk: Any) -> Response:
        actor = _user(request)
        export = (
            ReportExport.objects.select_related("definition")
            .filter(created_by=actor, pk=pk)
            .first()
        )
        if export is None or not _may_read_export(actor, export):
            raise NotFound()
        if export.status == ExportStatus.READY and (
            export.expires_at <= timezone.now() or export.file is None
        ):
            raise BusinessRuleError.from_code("REPORT_EXPORT_EXPIRED")
        if export.status != ExportStatus.READY or export.file is None:
            raise ValidationError({"detail": "export not ready"})
        url, link_expires = presign_get(export.file.object_key, export.file.original_name)
        audit.record(
            actor=actor,
            action=AuditAction.EXPORT,
            entity="reports.export",
            entity_id=export.pk,
            after={
                "dataset": export.definition.dataset if export.definition else None,
                "report_key": export.report_key or None,
                "format": export.format,
                "file_id": str(export.file_id),
            },
            request=request,
        )
        return Response({"download_url": url, "expires_at": link_expires.isoformat()})
