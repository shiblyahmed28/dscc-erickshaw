"""Appointment API (X3.3): ``/api/v1/licensing/…``, staff only.

Places are city-wide masters: any appointment user reads them; adding, changing and publishing
slots needs ``appointment.manage_places`` for all of the city. Appointments are reached through
their application (in scope, as every application) or because the user is assigned to them; one
out of reach is a 404.
"""

import uuid
from datetime import date
from typing import Any, cast

from django.db.models import F, Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import demo
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.models import User
from apps.iam.selectors import effective_access
from apps.workflow.enums import LICENCE_IN_PROGRESS_STATES, LICENCE_TYPES
from apps.workflow.models import Application

from . import appointment_serializers as ser
from . import appointments, checklists, selectors
from .models import Appointment, AppointmentPlace, AppointmentSlot

PAGE = "page.appointments"
SCHEDULE = "appointment.schedule"
MANAGE = "appointment.manage_places"
READ = (PAGE, SCHEDULE, MANAGE)


def _uuid(value: str, what: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise BusinessRuleError(
            "VALIDATION", f"{what} সঠিক নয়।", f"The {what} is not valid.", status=400
        ) from None


def _date(value: str) -> date:
    try:
        found = parse_date(value) if value else None
    except ValueError:  # a well-formed date that does not exist, such as 30 February
        found = None
    if found is None:
        raise BusinessRuleError("VALIDATION", "তারিখ সঠিক নয়।", "The date is not valid.", status=400)
    return found


def _manage_all(request: Request) -> None:
    if not effective_access(request.user).is_all(MANAGE):
        raise PermissionDenied()


def reachable_application(user: Any, permissions: tuple[str, ...], pk: Any) -> Application:
    """A licence application the user may reach through one of ``permissions``, or one they are
    assigned to; anything else is a 404."""
    app = Application.objects.filter(pk=pk, type__in=LICENCE_TYPES).first()
    if app is None or not selectors.reaches_application(user, permissions, app.pk):
        raise NotFound()
    return app


class PlaceViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {"list": READ, "create": MANAGE, "partial_update": MANAGE}
    serializer_class = ser.AppointmentPlaceSerializer
    queryset = AppointmentPlace.objects.all().order_by("name_en")

    @extend_schema(
        request=ser.AppointmentPlaceSerializer, responses={201: ser.AppointmentPlaceSerializer}
    )
    def create(self, request: Request) -> Response:
        _manage_all(request)
        body = ser.AppointmentPlaceSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        place = appointments.save_place(actor=request.user, request=request, **body.validated_data)
        return Response(ser.AppointmentPlaceSerializer(place).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=ser.AppointmentPlaceSerializer, responses={200: ser.AppointmentPlaceSerializer}
    )
    def partial_update(self, request: Request, pk: Any = None) -> Response:
        _manage_all(request)
        place = self.get_object()
        body = ser.AppointmentPlaceSerializer(place, data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        place = appointments.save_place(
            actor=request.user, place=place, request=request, **body.validated_data
        )
        return Response(ser.AppointmentPlaceSerializer(place).data)


class SlotViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """``GET ?place=&from=&to=&purpose=&open=1``: the published times."""

    permission_classes = [HasPermission]
    permission_map = {"list": READ, "bulk": MANAGE, "close": MANAGE, "reopen": MANAGE}
    serializer_class = ser.AppointmentSlotSerializer

    def get_queryset(self) -> Any:
        qs = AppointmentSlot.objects.select_related("place").order_by("date", "start_time", "pk")
        params = self.request.query_params
        if params.get("place"):
            qs = qs.filter(place_id=uuid.UUID(_uuid(params["place"], "place")))
        # TEMPORARY (ADR-X93): the demonstration aid also offers times that have begun or passed
        any_date = params.get("open") == "1" and demo.any_inspection_date()
        if params.get("from") and not any_date:
            qs = qs.filter(date__gte=_date(params["from"]))
        if params.get("to"):
            qs = qs.filter(date__lte=_date(params["to"]))
        if params.get("purpose"):
            qs = qs.filter(place__purposes__contains=[params["purpose"]])
        if params.get("open") == "1":
            now = timezone.localtime()
            if not any_date:
                qs = qs.filter(
                    Q(date__gt=now.date()) | Q(date=now.date(), start_time__gt=now.time())
                )
            qs = qs.filter(
                is_open=True,
                place__is_active=True,
                booked__lt=F("capacity"),
            )
        return qs

    @extend_schema(
        request=ser.AppointmentBulkSlotsInput, responses={201: ser.AppointmentBulkSlotsResult}
    )
    @action(detail=False, methods=["post"])
    def bulk(self, request: Request) -> Response:
        _manage_all(request)
        body = ser.AppointmentBulkSlotsInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        place = AppointmentPlace.objects.filter(pk=d["place"]).first()
        if place is None:
            raise NotFound()
        made = appointments.publish_slots(
            actor=request.user,
            place=place,
            date_from=d["date_from"],
            date_to=d["date_to"],
            weekdays=d["weekdays"],
            times=[(t["start"], t["end"]) for t in d["times"]],
            capacity=d["capacity"],
            skip_holidays=d["skip_holidays"],
            request=request,
        )
        return Response({"created": len(made)}, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={200: ser.AppointmentSlotSerializer})
    @action(detail=True, methods=["post"])
    def close(self, request: Request, pk: Any = None) -> Response:
        _manage_all(request)
        slot = appointments.close_slot(actor=request.user, slot=self.get_object(), request=request)
        return Response(ser.AppointmentSlotSerializer(slot).data)

    @extend_schema(request=None, responses={200: ser.AppointmentSlotSerializer})
    @action(detail=True, methods=["post"])
    def reopen(self, request: Request, pk: Any = None) -> Response:
        _manage_all(request)
        slot = appointments.reopen_slot(actor=request.user, slot=self.get_object(), request=request)
        return Response(ser.AppointmentSlotSerializer(slot).data)


class AppointmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """``GET ?mine=1&application=&from=&to=&status=``."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": (PAGE, SCHEDULE),
        "retrieve": (PAGE, SCHEDULE),
        "create": SCHEDULE,
        "reschedule": SCHEDULE,
        "cancel": SCHEDULE,
        "outcome": SCHEDULE,
    }
    serializer_class = ser.AppointmentSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):  # the schema generator has no user
            return Appointment.objects.none()
        writing = self.action in ("reschedule", "cancel", "outcome")
        code = SCHEDULE if writing else PAGE
        if not writing and not effective_access(self.request.user).has(PAGE):
            code = SCHEDULE
        qs = selectors.staff_appointments(self.request.user, code)
        if self.action != "list":
            return qs
        params = self.request.query_params
        if params.get("mine") == "1":
            qs = qs.filter(officers=cast(User, self.request.user))
        if params.get("application"):
            qs = qs.filter(application_id=_uuid(params["application"], "application"))
        if params.get("from"):
            qs = qs.filter(date__gte=_date(params["from"]))
        if params.get("to"):
            qs = qs.filter(date__lte=_date(params["to"]))
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        return qs.order_by("date", "start_time", "created_at")

    def _out(self, appointment: Appointment, code: int = 200) -> Response:
        # not scoped again: an officer reaching it by assignment may have just left it
        fresh = selectors.appointment_rows().get(pk=appointment.pk)
        return Response(ser.AppointmentSerializer(fresh).data, status=code)

    def _times(self, data: dict[str, Any]) -> dict[str, Any]:
        place = None
        if data.get("place"):
            place = AppointmentPlace.objects.filter(pk=data["place"]).first()
            if place is None:
                raise NotFound()
        return {
            "slot_id": data.get("slot"),
            "day": data.get("date"),
            "start_time": data.get("start_time"),
            "end_time": data.get("end_time"),
            "place": place,
            "location": data.get("location", ""),
        }

    @extend_schema(request=ser.AppointmentScheduleInput, responses={201: ser.AppointmentSerializer})
    def create(self, request: Request) -> Response:
        body = ser.AppointmentScheduleInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        app = reachable_application(request.user, (SCHEDULE,), d["application"])
        made = appointments.schedule(
            actor=request.user,
            application=app,
            purpose=d["purpose"],
            officer_ids=d["officers"],
            note=d["note"],
            **self._times(d),
        )
        return self._out(made, status.HTTP_201_CREATED)

    @extend_schema(
        request=ser.AppointmentRescheduleInput, responses={200: ser.AppointmentSerializer}
    )
    @action(detail=True, methods=["post"])
    def reschedule(self, request: Request, pk: Any = None) -> Response:
        appt = self.get_object()
        body = ser.AppointmentRescheduleInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        appointments.reschedule(
            actor=request.user,
            appointment=appt,
            officer_ids=d.get("officers"),
            reason=d["reason"],
            **self._times(d),
        )
        return self._out(appt)

    @extend_schema(request=ser.AppointmentCancelInput, responses={200: ser.AppointmentSerializer})
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: Any = None) -> Response:
        appt = self.get_object()
        body = ser.AppointmentCancelInput(data=request.data)
        body.is_valid(raise_exception=True)
        appointments.cancel(
            actor=request.user, appointment=appt, reason=body.validated_data["reason"]
        )
        return self._out(appt)

    @extend_schema(request=ser.AppointmentOutcomeInput, responses={200: ser.AppointmentSerializer})
    @action(detail=True, methods=["post"])
    def outcome(self, request: Request, pk: Any = None) -> Response:
        appt = self.get_object()
        body = ser.AppointmentOutcomeInput(data=request.data)
        body.is_valid(raise_exception=True)
        appointments.record_outcome(
            actor=request.user, appointment=appt, status=body.validated_data["status"]
        )
        return self._out(appt)


class OfficerOptionsView(APIView):
    """Who may be assigned to an appointment."""

    permission_classes = [HasPermission]
    permission_map = {"get": SCHEDULE}

    @extend_schema(responses={200: ser.AppointmentOfficerOption(many=True)})
    def get(self, request: Request) -> Response:
        return Response(
            [
                {"id": str(u.pk), "name": ser.person_name(u)}
                for u in appointments.assignable_officers()
            ]
        )


class ApplicationOptionsView(APIView):
    """What an application can have: appointment purposes and checklist kinds."""

    permission_classes = [HasPermission]
    permission_map = {"get": (PAGE, SCHEDULE, "page.checklists", "checklist.fill")}

    @extend_schema(responses={200: ser.LicensingApplicationOptions})
    def get(self, request: Request, pk: str) -> Response:
        app = reachable_application(
            request.user, (PAGE, SCHEDULE, "page.checklists", "checklist.fill"), pk
        )
        return Response(
            {
                "purposes": list(appointments.purposes_for(app)),
                "checklist_kinds": list(checklists.kinds_for_application(app)),
                "open": app.state in LICENCE_IN_PROGRESS_STATES,
            }
        )
