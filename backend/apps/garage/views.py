"""API of the garage and charging point licence module (X7.1).

Three things live here:

* ``/garage/options/`` — what the form offers (the settings, read at use time).
* ``/garage/counter/applications/`` — the counter entry: a ``data_entry_operator`` registers
  the applicant, fills the same form the citizen fills, attaches the same papers and submits.
  The payment is taken from the panel of X2.3 (``payment.record_counter``), not here.
* ``/garage/verification/{id}/`` — what the licence verification officer reads: the applicant in
  full (ADR-X01), the form, the documents and the mock NID check. The officer's decisions
  (approve / return / reject) go through the workflow's own task endpoints.
* ``/garage/site-visit/applications/`` — the garage inspector's list (X7.2): the applications
  waiting for the visit to the premises.

Nothing of another person's is shown, and nothing is masked on the staff screens.
"""

from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission, IsCitizenUser
from apps.iam.models import User
from apps.workflow import licence_apps, licence_views
from apps.workflow import selectors as workflow_selectors
from apps.workflow.enums import Channel

from . import enums, services, site_visit
from .serializers import (
    CounterApplicantInput,
    CounterDocumentInput,
    CounterFormInput,
    CounterSubmitInput,
    GarageFormOptionsSerializer,
    VerificationSummarySerializer,
)

# the counter entry needs this permission; the officer's screen needs the review page
CREATE_COUNTER = "application.create_counter"
VERIFY_PAGE = "page.applications"


def _user(request: Request) -> User:
    return cast(User, request.user)


def _app(request: Request, pk: str) -> Any:
    """The garage application of this id, as far as the officer may reach it."""
    qs = workflow_selectors.scope_applications(_user(request), VERIFY_PAGE)
    app = qs.filter(pk=pk, type=enums.TYPE).first()
    if app is None:
        raise NotFound()
    return app


def form_options() -> Any:
    """What the garage form offers: the charger types, the ownership bases, the papers the
    settings ask for, the sections and the per-NID limits. Nothing about any person."""
    return services.form_options()


class GarageFormOptionsView(APIView):
    """``GET``: what the garage form offers: the charger types, the ownership bases, the papers
    the settings ask for and the per-NID limits. Nothing about any person."""

    permission_classes = [HasPermission]
    permission_map = {"get": VERIFY_PAGE}

    @extend_schema(responses={200: GarageFormOptionsSerializer})
    def get(self, request: Request) -> Response:
        return Response(form_options())


class CitizenGarageOptionsView(APIView):
    """``GET``: the same options, for the citizen who fills the form (a citizen has no staff
    permission to read the staff screen). Nothing about any person."""

    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: GarageFormOptionsSerializer})
    def get(self, request: Request) -> Response:
        return Response(form_options())


class CounterApplicationView(APIView):
    """``POST``: the counter entry of a garage and charging point licence application (X7.1).

    The applicant is found by NID or registered at once; the application is created with the
    channel ``COUNTER`` (the officer is recorded as the one who assisted). The application fee
    (``GAR_APP``) is invoiced by the engine when the application is created, so the form opens
    after the payment — the officer then stores the form, attaches the papers and submits it.
    """

    permission_classes = [HasPermission]
    permission_map = {"get": CREATE_COUNTER, "post": CREATE_COUNTER}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        """The operator's own applications that still wait for the submit (G-017)."""
        rows = []
        for app in licence_apps.counter_unsubmitted(actor=_user(request), type=enums.TYPE):
            data = _payload(app)
            person = app.applicant_person
            data["applicant_name_bn"] = person.name_bn if person else ""
            data["applicant_name_en"] = person.name_en if person else ""
            rows.append(data)
        return Response(rows)

    @extend_schema(request=CounterApplicantInput, responses={201: dict})
    def post(self, request: Request) -> Response:
        body = CounterApplicantInput(data=request.data)
        body.is_valid(raise_exception=True)
        person = services.applicant_from_counter(
            actor=_user(request), data=body.validated_data, request=request
        )
        app = licence_apps.create(
            actor=_user(request),
            type=enums.TYPE,
            applicant=person,
            channel=Channel.COUNTER,
            request=request,
        )
        return Response(_payload(app), status=status.HTTP_201_CREATED)


class CounterFormView(APIView):
    """``POST``: the form the officer fills at the counter. The form is open only after the
    application fee is paid (the fee is first), so the officer takes the payment and then
    stores the form."""

    permission_classes = [HasPermission]
    permission_map = {"post": CREATE_COUNTER}

    @extend_schema(request=CounterFormInput, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        app = _counter_app(request, pk)
        body = CounterFormInput(data=request.data)
        body.is_valid(raise_exception=True)
        app = licence_apps.save_form(
            actor=_user(request),
            application=app,
            sections=body.validated_data["sections"],
            request=request,
        )
        return Response(_payload(app))


class CounterDocumentView(APIView):
    """``POST``: the papers a counter applicant brings with them."""

    permission_classes = [HasPermission]
    permission_map = {"post": CREATE_COUNTER}

    @extend_schema(request=CounterDocumentInput, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        app = _counter_app(request, pk)
        body = CounterDocumentInput(data=request.data)
        body.is_valid(raise_exception=True)
        licence_apps.attach_documents(
            actor=_user(request),
            application=app,
            documents=body.validated_data["documents"],
            request=request,
        )
        app.refresh_from_db()
        return Response(_payload(app))


class CounterSubmitView(APIView):
    """``POST``: the counter submits the application it has entered. The application fee
    (``GAR_APP``) is paid before the form opens, so a counter application that is still waiting
    for the payment cannot be submitted until the fee is taken."""

    permission_classes = [HasPermission]
    permission_map = {"post": CREATE_COUNTER}

    @extend_schema(request=CounterSubmitInput, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        app = _counter_app(request, pk)
        body = CounterSubmitInput(data=request.data)
        body.is_valid(raise_exception=True)
        app = licence_apps.submit(actor=_user(request), application=app, request=request)
        app.refresh_from_db()
        return Response(_payload(app))


class VerificationView(APIView):
    """``GET``: what the licence verification officer reads of a garage and charging point
    licence application: the applicant in full, the ticks, the form, the documents and the mock
    NID check."""

    permission_classes = [HasPermission]
    permission_map = {"get": VERIFY_PAGE}

    @extend_schema(responses={200: VerificationSummarySerializer})
    def get(self, request: Request, pk: str) -> Response:
        app = _app(request, pk)
        return Response(services.verification_summary(app))


class SiteVisitListView(APIView):
    """``GET``: the garage applications the garage inspector may reach — the ones waiting for
    the site visit. The applicant is shown in full (ADR-X01).

    The visit itself is booked through the X3.3 appointment panel and the site's checklist is
    filled through the X3.3 checklist screen; the inspector's own decision goes through the
    workflow's task endpoints (the same ones the CRO uses)."""

    permission_classes = [HasPermission]
    permission_map = {"get": VERIFY_PAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response({"rows": site_visit.rows_for(_user(request))})


# ------------------------------------------------------------------ helpers


def _counter_app(request: Request, pk: str) -> Any:
    """The counter application of this id: the officer's own, or any they may reach."""
    qs = workflow_selectors.scope_applications(_user(request), CREATE_COUNTER)
    app = qs.filter(pk=pk, type=enums.TYPE).first()
    if app is None:
        raise NotFound()
    return app


def _payload(app: Any) -> dict[str, Any]:
    """What the counter screen shows: the generic licence payload and the verification summary."""
    app.refresh_from_db()
    data = licence_views.common_payload(app)
    data["verification"] = services.verification_summary(app)
    return data
