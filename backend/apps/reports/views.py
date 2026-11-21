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
from apps.iam.models import User

from . import cache, filters, selectors
from .scope import DASHBOARD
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
