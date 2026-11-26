"""Reports API (docs/API.md `reports`). Dashboard endpoints need `page.dashboard`; a drill-down
needs the page permission of the list it opens. Every answer is scoped to the caller."""

from typing import Any, cast

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.generics import GenericAPIView
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission, user_has_permission
from apps.geo.models import OpZone
from apps.iam.models import User

from . import cache, dashboard, filters, selectors
from . import map as map_reads
from .scope import DASHBOARD, zone_scope
from .serializers import FilterParams, TrendParams


def _user(request: Request) -> User:
    return cast(User, request.user)


def _filters(request: Request) -> filters.Filters:
    try:
        return filters.parse(request.query_params)
    except ValueError as exc:
        raise ValidationError({"detail": f"invalid {exc}"}) from exc


class _Dashboard(APIView):
    permission_classes = [HasPermission]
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

    permission_classes = [HasPermission]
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
    @extend_schema(parameters=[FilterParams], responses={200: dict})
    def get(self, request: Request) -> Response:
        f = _filters(request)
        return Response(
            cache.cached(
                _user(request), "pipeline", f.key(), lambda: dashboard.pipeline(_user(request), f)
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

        qs = forms.outside_system_rows(_user(request))
        page = self.paginate_queryset(qs)
        rows = [forms.outside_system_row(p) for p in (page if page is not None else qs[:100])]
        return self.get_paginated_response(rows)

    def get_queryset(self) -> Any:  # pragma: no cover - pagination needs the attribute
        return []
