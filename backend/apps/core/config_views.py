"""Configuration API: regulatory rules and the working calendar (docs/API.md `core`).

View needs ``page.settings``; every write needs ``settings.rules_manage``. Rule changes are
versioned (ADR-017): ``POST .../versions/`` adds a version from a date, ``?dry_run=true`` only
reports what would change.
"""

from datetime import date
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import calendar, calendar_services, rule_services
from .models import RegulatoryRule, WorkingDay
from .permissions import HasPermission
from .rule_schemas import SCHEMAS
from .versioning import Plan

VIEW = "page.settings"
WRITE = "settings.rules_manage"


def _dry_run(request: Request) -> bool:
    return str(request.query_params.get("dry_run", "")).lower() in {"1", "true", "yes"}


def version_status(row: Any, today: date) -> str:
    if row.effective_from > today:
        return "FUTURE"
    if row.effective_to is not None and row.effective_to <= today:
        return "PAST"
    return "CURRENT"


class RuleVersionSerializer(s.ModelSerializer[RegulatoryRule]):
    status = s.SerializerMethodField()
    editable = s.SerializerMethodField()

    class Meta:
        model = RegulatoryRule
        fields = [
            "id",
            "code",
            "value",
            "description_bn",
            "description_en",
            "gazette_ref",
            "effective_from",
            "effective_to",
            "status",
            "editable",
        ]
        read_only_fields = fields

    def get_status(self, obj: RegulatoryRule) -> str:
        return version_status(obj, timezone.localdate())

    def get_editable(self, obj: RegulatoryRule) -> bool:
        return obj.effective_from > timezone.localdate()


class RuleChangeSerializer(s.Serializer[None]):
    value = s.JSONField()
    effective_from = s.DateField()
    gazette_ref = s.CharField(max_length=120, allow_blank=True)
    reason = s.CharField(max_length=500, allow_blank=True)


class RuleEditSerializer(s.Serializer[None]):
    value = s.JSONField(required=False)
    effective_from = s.DateField(required=False)
    gazette_ref = s.CharField(max_length=120, required=False, allow_blank=True)
    reason = s.CharField(max_length=500, allow_blank=True)


class ReasonSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=500, allow_blank=True)


def _plan_response(plan: Plan, rule: RegulatoryRule | None, *, created: bool) -> Response:
    body: dict[str, Any] = {"plan": plan.as_dict(), "rule": None}
    if rule is not None:
        body["rule"] = RuleVersionSerializer(rule).data
    code = status.HTTP_201_CREATED if (created and rule is not None) else status.HTTP_200_OK
    return Response(body, status=code)


class RulesListView(APIView):
    """``GET /core/rules/``: one row per rule code with the current and the next version."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        today = timezone.localdate()
        by_code: dict[str, list[RegulatoryRule]] = {}
        for row in RegulatoryRule.objects.order_by("code", "effective_from"):
            by_code.setdefault(row.code, []).append(row)
        out = []
        for code in sorted(SCHEMAS):
            rows = by_code.get(code, [])
            current = next((r for r in rows if version_status(r, today) == "CURRENT"), None)
            upcoming = next((r for r in rows if version_status(r, today) == "FUTURE"), None)
            out.append(
                {
                    "code": code,
                    "description_bn": (current.description_bn if current else ""),
                    "description_en": (current.description_en if current else ""),
                    "schema": SCHEMAS[code],
                    "current": RuleVersionSerializer(current).data if current else None,
                    "next": RuleVersionSerializer(upcoming).data if upcoming else None,
                    "version_count": len(rows),
                }
            )
        return Response(out)


class RuleSchemasView(APIView):
    """``GET /core/rules/schemas/``: the JSON Schema of every rule value (drives the editor)."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(SCHEMAS)


class RuleHistoryView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses=RuleVersionSerializer(many=True))
    def get(self, request: Request, code: str) -> Response:
        if code not in SCHEMAS:
            raise NotFound()
        rows = RegulatoryRule.objects.filter(code=code).order_by("effective_from")
        return Response(RuleVersionSerializer(rows, many=True).data)


class RuleVersionsView(APIView):
    """``POST /core/rules/{code}/versions/``: change a rule from a date."""

    permission_classes = [HasPermission]
    permission_map = {"post": WRITE}

    @extend_schema(request=RuleChangeSerializer, responses={201: dict, 200: dict})
    def post(self, request: Request, code: str) -> Response:
        if code not in SCHEMAS:
            raise NotFound()
        ser = RuleChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        out = rule_services.change_rule(
            actor=request.user,
            code=code,
            value=d["value"],
            effective_from=d["effective_from"],
            gazette_ref=d["gazette_ref"],
            reason=d["reason"],
            dry_run=_dry_run(request),
        )
        return _plan_response(out.plan, out.rule, created=True)


class RuleVersionDetailView(APIView):
    """``PATCH/DELETE /core/rules/versions/{id}/``: versions that have not started yet."""

    permission_classes = [HasPermission]
    permission_map = {"patch": WRITE, "delete": WRITE}

    def _rule(self, pk: str) -> RegulatoryRule:
        rule = RegulatoryRule.objects.filter(pk=pk).first()
        if rule is None:
            raise NotFound()
        return rule

    @extend_schema(request=RuleEditSerializer, responses={200: dict})
    def patch(self, request: Request, pk: str) -> Response:
        ser = RuleEditSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        out = rule_services.edit_future_rule(
            actor=request.user,
            rule=self._rule(pk),
            reason=d["reason"],
            value=d.get("value"),
            effective_from=d.get("effective_from"),
            gazette_ref=d.get("gazette_ref"),
            dry_run=_dry_run(request),
        )
        return _plan_response(out.plan, out.rule, created=False)

    @extend_schema(request=ReasonSerializer, responses={200: dict})
    def delete(self, request: Request, pk: str) -> Response:
        ser = ReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        out = rule_services.delete_future_rule(
            actor=request.user,
            rule=self._rule(pk),
            reason=ser.validated_data["reason"],
            dry_run=_dry_run(request),
        )
        return _plan_response(out.plan, None, created=False)


# ------------------------------------------------------------------ calendar


class CalendarDaySerializer(s.Serializer[None]):
    is_working_day = s.BooleanField()
    note_bn = s.CharField(max_length=200, required=False, allow_blank=True, default="")
    note_en = s.CharField(max_length=200, required=False, allow_blank=True, default="")
    reason = s.CharField(max_length=500, allow_blank=True)


class CalendarImportSerializer(s.Serializer[None]):
    file_id = s.UUIDField()
    commit = s.BooleanField(default=False)
    reason = s.CharField(max_length=500, required=False, allow_blank=True, default="")


def _exception(row: WorkingDay, today: date) -> dict[str, Any]:
    return {
        "date": row.date.isoformat(),
        "is_working_day": row.is_working_day,
        "note_bn": row.note_bn,
        "note_en": row.note_en,
        "past": row.date < today,
    }


class CalendarYearView(APIView):
    """``GET /core/calendar/?year=2026``: the exceptions of a year plus the weekend days."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        today = timezone.localdate()
        try:
            year = int(request.query_params.get("year", today.year))
        except ValueError as exc:
            raise ValidationError({"year": "Enter a year."}) from exc
        if not 2000 <= year <= 2100:
            raise ValidationError({"year": "Enter a year between 2000 and 2100."})
        rows = WorkingDay.objects.filter(date__year=year).order_by("date")
        return Response(
            {
                "year": year,
                "today": today.isoformat(),
                "weekend_days": sorted(calendar.WEEKEND_DAYS),
                "exceptions": [_exception(r, today) for r in rows],
            }
        )


class CalendarDayView(APIView):
    """``PUT/DELETE /core/calendar/{date}/``: set or clear one date."""

    permission_classes = [HasPermission]
    permission_map = {"put": WRITE, "delete": WRITE}

    @extend_schema(request=CalendarDaySerializer, responses={200: dict})
    def put(self, request: Request, day: date) -> Response:
        ser = CalendarDaySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        row = calendar_services.set_working_day(
            actor=request.user,
            day=day,
            is_working_day=d["is_working_day"],
            reason=d["reason"],
            note_bn=d["note_bn"],
            note_en=d["note_en"],
        )
        return Response(
            {
                "date": day.isoformat(),
                "is_working_day": calendar.is_working_day(day),
                "exception": _exception(row, timezone.localdate()) if row else None,
            }
        )

    @extend_schema(request=ReasonSerializer, responses={200: dict})
    def delete(self, request: Request, day: date) -> Response:
        ser = ReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        calendar_services.remove_working_day(
            actor=request.user, day=day, reason=ser.validated_data["reason"]
        )
        return Response(
            {
                "date": day.isoformat(),
                "is_working_day": calendar.is_working_day(day),
                "exception": None,
            }
        )


class CalendarImportView(APIView):
    """``POST /core/calendar/import/``: validate (``commit=false``) or apply a CSV."""

    permission_classes = [HasPermission]
    permission_map = {"post": WRITE}

    @extend_schema(request=CalendarImportSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        ser = CalendarImportSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        report = calendar_services.import_calendar_csv(
            actor=request.user, file_id=d["file_id"], commit=d["commit"], reason=d["reason"]
        )
        return Response(report.as_dict())


class WorkingDaysView(APIView):
    """``GET /core/calendar/working-days/?from=2026-12-01&n=30``: the date n working days later."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        try:
            start = date.fromisoformat(str(request.query_params.get("from", "")))
        except ValueError as exc:
            raise ValidationError({"from": "Enter a date as YYYY-MM-DD."}) from exc
        try:
            n = int(request.query_params.get("n", ""))
        except ValueError as exc:
            raise ValidationError({"n": "Enter a whole number."}) from exc
        if not 0 <= n <= 3650:
            raise ValidationError({"n": "Enter a number from 0 to 3650."})
        return Response(
            {
                "from": start.isoformat(),
                "n": n,
                "result": calendar.add_working_days(start, n).isoformat(),
            }
        )
