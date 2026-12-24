"""The driving exam's API (X6.2): what the examiner does.

Four things live here:

* ``/driving/exam/applications/{id}/`` — the exam summary: the attempts, the rules in force and
  the booking. The applicant is shown in full (ADR-X01): nothing is masked on a staff screen.
* ``/driving/exam/applications/{id}/book/`` — booking the exam at an exam-centre slot. The slot
  is taken under a row lock by the X3.3 engine, so two officers cannot both take the last place.
* ``/driving/exam/applications/{id}/attempt/`` — recording the result of an exam (the signed
  score sheet becomes the application's attempt).
* ``/driving/exam/applications/{id}/absence/`` — recording that the applicant did not come.

The examiner holds ``appointment.schedule`` (the time), ``checklist.fill`` (the marks) and
``page.checklists`` (the score sheets). Every write is audited and every query is scoped.
"""

from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission
from apps.iam.models import User
from apps.workflow import selectors as workflow_selectors
from apps.workflow.enums import TaskStatus

from . import enums, exam
from .exam_serializers import (
    ExamAbsenceInput,
    ExamAttemptInput,
    ExamBookInput,
    ExamCancelInput,
    ExamSummarySerializer,
)

# the examiner's time, the examiner's marks and the score sheets
SCHEDULE = "appointment.schedule"
FILL = "checklist.fill"
PAGE = "page.checklists"


def _user(request: Request) -> User:
    return cast(User, request.user)


def _scoped(request: Request, perms: tuple[str, ...] = (PAGE, FILL, SCHEDULE)) -> Any:
    """The driving applications the examiner may reach, scoped by those of ``perms`` they hold:
    a write is scoped by its own permission only, never widened by a wider read scope.

    It was scoped by ``page.checklists`` alone, so a custom role holding only
    ``appointment.schedule`` fell back to its own records and got a 404 (XR-2).
    """
    from apps.iam.selectors import effective_access

    user = _user(request)
    access = effective_access(user)
    held = [perm for perm in perms if access.scopes_for(perm)]
    qs = workflow_selectors.scope_applications(user, held[0] if held else PAGE)
    for perm in held[1:]:
        qs = qs | workflow_selectors.scope_applications(user, perm)
    return qs.filter(type=enums.TYPE).distinct()


def _app(request: Request, pk: str, *perms: str) -> Any:
    """The driving application of this id, as far as the examiner may reach it."""
    qs = _scoped(request, perms or (PAGE, FILL, SCHEDULE))
    app = qs.filter(pk=pk, type=enums.TYPE).first()
    if app is None:
        raise NotFound()
    return app


class ExamSummaryView(APIView):
    """``GET``: the exam of an application — the attempts, the rules in force and the booking."""

    permission_classes = [HasPermission]
    permission_map = {"get": (PAGE, FILL, SCHEDULE)}

    @extend_schema(responses={200: ExamSummarySerializer})
    def get(self, request: Request, pk: str) -> Response:
        app = _app(request, pk)
        return Response(exam.summary(app))


class ExamBookView(APIView):
    """``POST``: book the exam at an exam-centre slot.

    The applicant is told the time on every channel by the X3.3 engine's own
    ``appointment.scheduled`` event.
    """

    permission_classes = [HasPermission]
    permission_map = {"post": SCHEDULE}

    @extend_schema(request=ExamBookInput, responses={200: ExamSummarySerializer})
    def post(self, request: Request, pk: str) -> Response:
        app = _app(request, pk, SCHEDULE)
        body = ExamBookInput(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        exam.book(
            actor=_user(request),
            app=app,
            slot_id=data["slot"],
            officer_ids=tuple(data.get("officer_ids") or ()),
            note=data.get("note", ""),
            request=request,
        )
        return Response(exam.summary(app))


class ExamCancelView(APIView):
    """``POST``: cancel the booked exam; the slot's place is given back."""

    permission_classes = [HasPermission]
    permission_map = {"post": SCHEDULE}

    @extend_schema(request=ExamCancelInput, responses={200: ExamSummarySerializer})
    def post(self, request: Request, pk: str) -> Response:
        app = _app(request, pk, SCHEDULE)
        body = ExamCancelInput(data=request.data)
        body.is_valid(raise_exception=True)
        exam.cancel_booking(
            actor=_user(request), app=app, reason=body.validated_data["reason"], request=request
        )
        return Response(exam.summary(app))


class ExamAttemptView(APIView):
    """``POST``: record the result of an exam.

    The marks are written through the X3.3 checklist endpoints (the examiner fills the three
    parts of the score sheet and signs it); this records the attempt and applies the retake
    rules: the applicant may sit the exam only while the learner permit is valid, only within
    the attempt cap, and only after the wait.
    """

    permission_classes = [HasPermission]
    permission_map = {"post": FILL}

    @extend_schema(request=ExamAttemptInput, responses={200: ExamSummarySerializer})
    def post(self, request: Request, pk: str) -> Response:
        from apps.licensing.models import ChecklistRun

        app = _app(request, pk, FILL)
        body = ExamAttemptInput(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        run = ChecklistRun.objects.filter(pk=data["run"], application=app).first()
        if run is None:
            raise NotFound()
        exam.record_attempt(
            actor=_user(request),
            app=app,
            run=run,
            exam_date=data.get("exam_date"),
            request=request,
        )
        return Response(exam.summary(app))


class ExamAbsenceView(APIView):
    """``POST``: record that the applicant did not come to the exam.

    Whether an absence counts as an attempt is the setting ``DL_MISSED_COUNTS_AS_ATTEMPT``.
    """

    permission_classes = [HasPermission]
    permission_map = {"post": FILL}

    @extend_schema(request=ExamAbsenceInput, responses={200: ExamSummarySerializer})
    def post(self, request: Request, pk: str) -> Response:
        from apps.licensing.models import Appointment

        app = _app(request, pk, FILL)
        body = ExamAbsenceInput(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        appointment = Appointment.objects.filter(
            pk=data["appointment"], application=app, purpose=exam.PURPOSE
        ).first()
        if appointment is None:
            raise NotFound()
        exam.record_absence(
            actor=_user(request),
            app=app,
            appointment=appointment,
            exam_date=data.get("exam_date"),
            request=request,
        )
        return Response(exam.summary(app))


class ExamListView(APIView):
    """``GET``: the driving applications whose exam the examiner may reach — the ones waiting
    for a time or for a result."""

    permission_classes = [HasPermission]
    permission_map = {"get": (PAGE, FILL, SCHEDULE)}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        # only those whose EXAM stage is open: not the unverified and not the finished ones
        qs = _scoped(request).filter(
            approval_tasks__step__code="EXAM", approval_tasks__status=TaskStatus.PENDING
        )
        rows = [
            {
                "id": str(app.pk),
                "application_no": app.application_no,
                "state": app.state,
                "applicant_name": (
                    app.applicant_person.name_bn if app.applicant_person is not None else ""
                ),
            }
            for app in qs.order_by("-created_at")[:100]
        ]
        return Response({"rows": rows}, status=status.HTTP_200_OK)
