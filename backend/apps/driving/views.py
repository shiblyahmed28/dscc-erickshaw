"""API of the driving licence module (X6.1): the learner permit application.

Three things live here:

* ``/driving/options/`` — what the form offers (the settings, read at use time).
* ``/driving/counter/applications/`` — the counter entry (X6.1): a ``data_entry_operator``
  registers the applicant, fills the same form the citizen fills, attaches the same papers and
  submits. The payment is taken from the panel of X2.3 (``payment.record_counter``), not here.
* ``/driving/verification/{id}/`` — what the licence verification officer reads: the applicant
  in full (ADR-X01), the form, the documents and the mock NID check. The officer's decisions
  (approve / return / reject) go through the workflow's own task endpoints.

Nothing of another person's is shown, and nothing is masked on the staff screens.
"""

from typing import Any, cast

from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, IsCitizenUser
from apps.iam.models import User
from apps.workflow import licence_apps, licence_views
from apps.workflow import selectors as workflow_selectors
from apps.workflow.enums import Channel

from . import enums, services
from .serializers import (
    CounterApplicationInput,
    CounterDocumentInput,
    CounterSubmitInput,
    DrivingFormOptionsSerializer,
    VerificationSummarySerializer,
)

# the counter entry needs this permission; the officer's screen needs the review page
CREATE_COUNTER = "application.create_counter"
VERIFY_PAGE = "page.applications"


def _user(request: Request) -> User:
    return cast(User, request.user)


def _app(request: Request, pk: str) -> Any:
    """The driving application of this id, as far as the officer may reach it."""
    qs = workflow_selectors.scope_applications(_user(request), VERIFY_PAGE)
    app = qs.filter(pk=pk, type=enums.TYPE).first()
    if app is None:
        raise NotFound()
    return app


def form_options() -> Any:
    """What the driving form offers: the blood groups, the papers the settings ask for and the
    minimum age. Nothing about any person."""
    from apps.workflow import required_documents

    papers = required_documents.documents_for(enums.TYPE)
    data = {
        "blood_groups": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"],
        "required_documents": sorted(d.key for d in papers if d.required),
        "optional_documents": sorted(d.key for d in papers if not d.required),
        "minimum_age": services.minimum_age(),
        "sections": ["personal", "address"],
    }
    return DrivingFormOptionsSerializer(cast(Any, data)).data


class DrivingFormOptionsView(APIView):
    """``GET``: what the driving form offers: the blood groups, the papers the settings ask for
    and the minimum age. Nothing about any person."""

    permission_classes = [HasPermission]
    permission_map = {"get": VERIFY_PAGE}

    @extend_schema(responses={200: DrivingFormOptionsSerializer})
    def get(self, request: Request) -> Response:
        return Response(form_options())


class CitizenDrivingOptionsView(APIView):
    """``GET``: the same options, for the citizen who fills the form (a citizen has no staff
    permission to read the staff screen). Nothing about any person."""

    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: DrivingFormOptionsSerializer})
    def get(self, request: Request) -> Response:
        return Response(form_options())


class CounterApplicationView(APIView):
    """``POST``: the counter entry of a learner permit application (X6.1).

    The applicant is found by NID or registered at once; the application is created with the
    channel ``COUNTER`` (the officer is recorded as the one who assisted), the form is stored
    through the module's own form and the papers are attached. The application is left open:
    the officer attaches the papers and submits it (the learner fee is invoiced by the chain's
    payment stage, after the submit).
    """

    permission_classes = [HasPermission]
    permission_map = {"post": CREATE_COUNTER}

    @extend_schema(request=CounterApplicationInput, responses={201: dict})
    def post(self, request: Request) -> Response:
        body = CounterApplicationInput(data=request.data)
        body.is_valid(raise_exception=True)
        applicant = body.validated_data["applicant"]
        sections = body.validated_data["sections"]
        person = _applicant(request, applicant)
        app = licence_apps.create(
            actor=_user(request),
            type=enums.TYPE,
            applicant=person,
            channel=Channel.COUNTER,
            request=request,
        )
        licence_apps.save_form(
            actor=_user(request), application=app, sections=sections, request=request
        )
        return Response(_payload(app), status=status.HTTP_201_CREATED)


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
    """``POST``: the counter submits the application it has entered. The learner fee is invoiced
    by the chain's payment stage, after the submit."""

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
    """``GET``: what the licence verification officer reads of a learner permit application:
    the applicant in full, the form, the documents and the mock NID check."""

    permission_classes = [HasPermission]
    permission_map = {"get": VERIFY_PAGE}

    @extend_schema(responses={200: VerificationSummarySerializer})
    def get(self, request: Request, pk: str) -> Response:
        app = _app(request, pk)
        return Response(services.verification_summary(app))


class LearnerPermitView(APIView):
    """``GET``: the learner permit of an issued application (the number, the validity and a link
    to its PDF). The permit itself is a ``licensing.Licence`` of the kind ``LEARNER``."""

    permission_classes = [HasPermission]
    permission_map = {"get": VERIFY_PAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        from apps.core import storage
        from apps.licensing import pdf_service
        from apps.licensing.models import Licence

        app = _app(request, pk)
        licence = Licence.objects.filter(source_application=app, kind=enums.KIND).first()
        if licence is None:
            raise BusinessRuleError.from_code("LICENCE_NOT_FOUND")
        file = licence.pdf_file
        if file is None:
            file = pdf_service.make_pdf(licence_id=licence.pk, actor=request.user)
        url, expires = ("", None)
        if file is not None:
            url, expires = storage.presign_get(file.object_key, file.original_name)
        return Response(
            {
                "id": str(licence.pk),
                "licence_no": licence.licence_no,
                "kind": licence.kind,
                "status": licence.status,
                "valid_until": licence.valid_until.isoformat() if licence.valid_until else "",
                "pdf_url": url,
                "expires_at": expires.isoformat() if expires else "",
            }
        )


# ------------------------------------------------------------------ helpers


def _applicant(request: Request, data: dict[str, Any]) -> Any:
    """The person who applies at the counter: the one the NID names, or a new registration.

    The NID is looked up through its keyed hash and never travels in a URL. A person who is
    already registered is used as they are; the officer's typed details do not overwrite what
    the register already holds.
    """
    from apps.person import selectors as person_selectors
    from apps.person import services as person_services

    nid = str(data.get("nid") or "").strip()
    person = person_selectors.lookup_by_nid(nid) if nid else None
    if person is not None:
        return person
    with transaction.atomic():
        return person_services.create_person(
            actor=_user(request),
            nid=nid or None,
            name_bn=data.get("name_bn", ""),
            name_en=data.get("name_en", ""),
            father_name=data.get("father_name", ""),
            mother_name=data.get("mother_name", ""),
            date_of_birth=data.get("date_of_birth"),
            mobile=data.get("mobile", ""),
            email=data.get("email", ""),
            request=request,
        )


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
