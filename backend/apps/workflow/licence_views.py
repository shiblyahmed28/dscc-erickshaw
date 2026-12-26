"""Licence application API (X3.2).

Citizens (``/api/v1/citizen/licence-applications/``): their own licence applications only; any
other id is the same neutral 404. Staff (``/api/v1/workflow/licence-applications/{id}/``): the
generic review payload (applicant in full, form sections, documents, invoices, history, the open
task the officer may act on); actions go through the existing task and document endpoints.
"""

import uuid
from typing import Any, cast

from django.db.models import F
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.citizen.throttles import CitizenStepThrottle
from apps.core import pii
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, IsCitizenUser
from apps.iam.models import User

from . import approval_selectors, approvals, licence_apps, required_documents, selectors
from .enums import LICENCE_TYPES, ApplicationType
from .models import Application
from .serializers import clean_form_data


def _next_words(app: Application) -> dict[str, str]:
    from apps.citizen.next_actions import next_action

    step = next_action(app)
    return {"bn": step["text_bn"], "en": step["text_en"]}


def _last_payment(invoice: Any) -> dict[str, str] | None:
    """The newest try to pay: who comes back from the provider learns how it ended."""
    p = invoice.payments.order_by("-created_at").first()
    return {"payment_no": p.payment_no, "status": p.status} if p else None


def _invoices(app: Application) -> list[dict[str, Any]]:
    return [
        {
            "id": str(i.pk),
            "invoice_no": i.invoice_no,
            "status": i.status,
            "total": str(i.total),
            "codes": list(i.lines.values_list("code", flat=True)),
            "last_payment": _last_payment(i),
        }
        for i in app.invoices.order_by("created_at")
    ]


def _documents(app: Application) -> list[dict[str, Any]]:
    rows = app.documents.select_related("file").order_by("created_at")
    keys = {(str(d.doc_type), d.subtype): d.key for d in required_documents.documents_of(app)}
    return [
        {
            "id": str(d.pk),
            "key": keys.get((d.doc_type, d.subtype), ""),
            "doc_type": d.doc_type,
            "status": d.status,
            "file_id": str(d.file_id) if d.file_id else None,
            "file_name": d.file.original_name if d.file else "",
            "remarks": d.remarks,
        }
        for d in rows
    ]


def _required(app: Application) -> list[dict[str, Any]]:
    missing = set(licence_apps.missing_documents(app))
    return [
        {"key": d.key, "doc_type": d.doc_type, "required": d.required, "missing": d.key in missing}
        for d in required_documents.documents_of(app)
    ]


def _history(app: Application) -> list[dict[str, Any]]:
    from apps.citizen.next_actions import history_labels

    rows = list(app.status_history.order_by("at", "id"))
    words = history_labels(app, [h.state for h in rows])
    return [
        {"state": h.state, "label": label, "at": h.at.isoformat(), "note": h.note}
        for h, label in zip(rows, words, strict=True)
    ]


def _licence(app: Application) -> dict[str, Any] | None:
    from apps.licensing import selectors as licensing_selectors
    from apps.licensing.models import Licence

    # a manufacturer application issues two (X5.2): the company's, which has no parent, first
    licence = (
        Licence.objects.filter(source_application=app)
        .order_by(F("parent_id").asc(nulls_first=True))
        .first()
    )
    if licence is None:
        part = (app.form_data or {}).get("licence") or {}
        about = part.get("renews") or part.get("target")  # a renewal, or a larger quota (X5.3)
        licence = Licence.objects.filter(pk=about).first() if about else None
    if licence is None:
        return None
    return {
        "id": str(licence.pk),
        "licence_no": licence.licence_no,
        "status": licence.status,
        "kind": licence.kind,
        "valid_until": licence.valid_until.isoformat() if licence.valid_until else None,
        "subject": licensing_selectors.subject_label(licence),
    }


def _issued(app: Application) -> list[dict[str, str]]:
    """Every licence the application issued: garage and charging are two papers (B-152)."""
    from apps.licensing.models import Licence

    rows = Licence.objects.filter(source_application=app).order_by("created_at", "licence_no")
    return [{"id": str(x.pk), "licence_no": x.licence_no, "kind": x.kind} for x in rows]


def _company(app: Application) -> dict[str, Any] | None:
    """X5.3: the company an application of the manufacturer portal is about, and for a larger
    quota the model licence it is asked for."""
    from apps.licensing import selectors as licensing_selectors
    from apps.licensing.models import Licence

    part = (app.form_data or {}).get("licence") or {}
    organisation_id = part.get("organisation_id")
    if not organisation_id:
        return None
    company = licensing_selectors.manufacturer_licence(organisation_id)
    target = Licence.objects.filter(pk=part["target"]).first() if part.get("target") else None
    organisation = company.organisation if company else None
    return {
        "name_bn": organisation.name_bn if organisation else "",
        "name_en": organisation.name_en if organisation else "",
        "licence_no": company.licence_no if company else "",
        "target": (
            {
                "licence_no": target.licence_no,
                "model": licensing_selectors.subject_label(target),
                "quota_total": target.quota_total,
                "quota_used": target.quota_used,
            }
            if target
            else None
        ),
    }


def common_payload(app: Application) -> dict[str, Any]:
    from apps.citizen.next_actions import state_label

    form = app.form_data or {}
    return {
        "id": str(app.pk),
        "type": app.type,
        "application_no": app.application_no,
        "state": app.state,
        "state_label": state_label(app, app.state),
        "next_action": _next_words(app),
        "created_at": app.created_at.isoformat(),
        "submitted_at": app.submitted_at.isoformat() if app.submitted_at else None,
        "form_open": app.state in licence_apps.EDITABLE,
        "can_withdraw": app.state in licence_apps.WITHDRAWABLE,
        # a NID in a section is stored sealed; the reader (staff, or the applicant who typed it)
        # gets it in full (ADR-X01, ADR-X12)
        "sections": clean_form_data(form.get("sections") or {}),
        "licence_kind": (form.get("licence") or {}).get("kind", ""),
        "model_change": (form.get("licence") or {}).get("change", ""),
        "company": _company(app),
        "invoices": _invoices(app),
        "required_documents": _required(app),
        "documents": _documents(app),
        "history": _history(app),
        "licence": _licence(app),
        "licences": _issued(app),
        # X5.2: where the company login of an issued manufacturer licence was sent
        "company_login": (form.get("issue") or {}).get("login_email", ""),
    }


def _form_mobile(app: Application) -> str:
    sections = (app.form_data or {}).get("sections") or {}
    return str((sections.get("personal") or {}).get("mobile") or "")


def review_payload(app: Application) -> dict[str, Any]:
    """What a reviewer reads of a licence application: the officer page and, read-only, the
    committee round page (X3.4). Staff only; the caller has checked the reach."""
    person = app.applicant_person
    data = common_payload(app)
    data["flags"] = list(app.flags)  # staff only: a WARN limit, an unreachable hub (audit X3)
    data["applicant"] = (
        {
            "id": str(person.pk),
            "name_bn": person.name_bn,
            "name_en": person.name_en,
            "nid": pii.plain_nid(person),  # staff see it in full (ADR-X01)
            # a profile made without one: the number typed on the form
            "mobile": person.mobile or _form_mobile(app),
            "email": person.email,
            "address": person.present_address,
        }
        if person
        else None
    )
    return data


class LicenceApplicationSerializer(s.Serializer):
    """Shape of the citizen and staff payloads (for the OpenAPI schema)."""

    id = s.UUIDField()
    type = s.CharField()
    application_no = s.CharField()
    state = s.CharField()
    state_label = s.DictField(child=s.CharField())
    next_action = s.DictField(child=s.CharField())
    created_at = s.DateTimeField()
    submitted_at = s.DateTimeField(allow_null=True)
    form_open = s.BooleanField()
    can_withdraw = s.BooleanField()
    sections = s.DictField()
    licence_kind = s.CharField()
    invoices = s.ListField(child=s.DictField())
    required_documents = s.ListField(child=s.DictField())
    documents = s.ListField(child=s.DictField())
    history = s.ListField(child=s.DictField())
    licence = s.DictField(allow_null=True)
    licences = s.ListField(child=s.DictField())
    company_login = s.CharField(allow_blank=True)
    model_change = s.CharField(allow_blank=True)
    company = s.DictField(allow_null=True)


class StaffLicenceApplicationSerializer(LicenceApplicationSerializer):
    applicant = s.DictField(allow_null=True)
    task = s.DictField(allow_null=True)
    waiting_for = s.ListField(child=s.DictField(), required=False)


# what a citizen may start here (REVISION_X §8): a model approval comes from the manufacturer
# portal (X5.3)
CITIZEN_TYPES = ("DRIVING_LICENCE", "GARAGE_LICENCE", "MANUFACTURER_LICENCE", "LICENCE_RENEWAL")


class LicenceAppCreateInput(s.Serializer):
    type = s.ChoiceField(choices=list(CITIZEN_TYPES))
    renews = s.UUIDField(required=False, allow_null=True)


class LicenceAppFormInput(s.Serializer):
    sections = s.DictField(child=s.DictField())


class LicenceAppDocumentsInput(s.Serializer):
    documents = s.DictField(child=s.ListField(child=s.UUIDField(), max_length=10))


class LicenceAppReasonInput(s.Serializer):
    reason = s.CharField(max_length=300)


# ------------------------------------------------------------------ citizen


def _user(request: Request) -> User:
    return cast(User, request.user)


def _mine(request: Request) -> Any:
    person_id = getattr(_user(request), "person_id", None)
    if person_id is None:
        return Application.objects.none()
    return Application.objects.filter(applicant_person_id=person_id, type__in=LICENCE_TYPES)


def _own(request: Request, pk: str) -> Application:
    try:
        uuid.UUID(str(pk))
    except ValueError:
        raise NotFound() from None
    app = _mine(request).filter(pk=pk).first()
    if app is None:
        raise NotFound()
    return app


def _own_writable(request: Request, pk: str) -> Application:
    """The licence holder sees the company's model application (X5.3) but does not change it:
    the company's users do, in the manufacturer portal."""
    app = _own(request, pk)
    part = (app.form_data or {}).get("licence") or {}
    if app.type == ApplicationType.MODEL_APPROVAL and part.get("change"):
        raise BusinessRuleError.from_code("MFR_APPLICATION_IN_PORTAL")
    return app


class CitizenLicenceApplicationsView(APIView):
    """``GET``: the citizen's licence applications; ``POST {type, renews?}``: a new one, in
    APP_FEE_DUE with its fee invoice (pay it on the payment page)."""

    permission_classes = [IsCitizenUser]

    def get_throttles(self) -> list[Any]:
        from apps.citizen.throttles import DraftCreateThrottle

        # the same daily cap as registration drafts (each makes an invoice), beside the defaults
        extra = [DraftCreateThrottle()] if self.request.method == "POST" else []
        return [*super().get_throttles(), *extra]

    @extend_schema(responses={200: LicenceApplicationSerializer(many=True)})
    def get(self, request: Request) -> Response:
        return Response([common_payload(a) for a in _mine(request).order_by("-created_at")])

    @extend_schema(request=LicenceAppCreateInput, responses={201: LicenceApplicationSerializer})
    def post(self, request: Request) -> Response:
        body = LicenceAppCreateInput(data=request.data)
        body.is_valid(raise_exception=True)
        person = getattr(_user(request), "person", None)
        if person is None:
            raise BusinessRuleError.from_code("PROFILE_INCOMPLETE")
        from apps.licensing import application_issue

        if not application_issue.ready_for(body.validated_data["type"]):
            # nothing could issue it yet: refuse before the citizen pays (X5 opens it)
            raise BusinessRuleError.from_code("LICENCE_TYPE_NOT_OPEN")
        app = licence_apps.create(
            actor=_user(request),
            type=body.validated_data["type"],
            applicant=person,
            renews=body.validated_data.get("renews"),
            request=request,
        )
        return Response(common_payload(app), status=status.HTTP_201_CREATED)


class CitizenLicenceApplicationView(APIView):
    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: LicenceApplicationSerializer})
    def get(self, request: Request, pk: str) -> Response:
        return Response(common_payload(_own(request, pk)))


class CitizenLicenceFormView(APIView):
    permission_classes = [IsCitizenUser]

    def get_throttles(self) -> list[Any]:
        # a refusal can say something (a company address already in use, X5.2): limit the tries
        return [CitizenStepThrottle(), *super().get_throttles()]

    @extend_schema(request=LicenceAppFormInput, responses={200: LicenceApplicationSerializer})
    def put(self, request: Request, pk: str) -> Response:
        app = _own_writable(request, pk)
        body = LicenceAppFormInput(data=request.data)
        body.is_valid(raise_exception=True)
        app = licence_apps.save_form(
            actor=_user(request),
            application=app,
            sections=body.validated_data["sections"],
            request=request,
        )
        return Response(common_payload(app))


class CitizenLicenceDocumentsView(APIView):
    permission_classes = [IsCitizenUser]

    @extend_schema(request=LicenceAppDocumentsInput, responses={200: LicenceApplicationSerializer})
    def post(self, request: Request, pk: str) -> Response:
        app = _own_writable(request, pk)
        body = LicenceAppDocumentsInput(data=request.data)
        body.is_valid(raise_exception=True)
        licence_apps.attach_documents(
            actor=_user(request),
            application=app,
            documents=body.validated_data["documents"],
            request=request,
        )
        app.refresh_from_db()
        return Response(common_payload(app))


class CitizenLicenceSubmitView(APIView):
    permission_classes = [IsCitizenUser]

    @extend_schema(request=None, responses={200: LicenceApplicationSerializer})
    def post(self, request: Request, pk: str) -> Response:
        app = licence_apps.submit(
            actor=_user(request), application=_own_writable(request, pk), request=request
        )
        app.refresh_from_db()
        return Response(common_payload(app))


class CitizenLicenceWithdrawView(APIView):
    permission_classes = [IsCitizenUser]

    @extend_schema(request=LicenceAppReasonInput, responses={200: LicenceApplicationSerializer})
    def post(self, request: Request, pk: str) -> Response:
        body = LicenceAppReasonInput(data=request.data)
        body.is_valid(raise_exception=True)
        app = licence_apps.withdraw(
            actor=_user(request),
            application=_own_writable(request, pk),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(common_payload(app))


# ------------------------------------------------------------------ staff


class LicenceApplicationReviewView(APIView):
    """``GET /workflow/licence-applications/{id}/``: the generic officer review payload. Scoped
    like every application (``selectors.scope_applications``); out of scope is a 404."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("page.applications", "page.approvals")}

    @extend_schema(responses={200: StaffLicenceApplicationSerializer})
    def get(self, request: Request, pk: str) -> Response:
        user = _user(request)
        qs = selectors.scope_applications(user, "page.applications") | selectors.scope_applications(
            user, "page.approvals"
        )
        app = qs.filter(pk=pk, type__in=LICENCE_TYPES).first()
        if app is None:
            raise NotFound()
        task = approval_selectors.acting_task_for(user, app)
        data = review_payload(app)
        data["task"] = (
            {
                "id": str(task.pk),
                "step_bn": task.step.name_bn,
                "step_en": task.step.name_en,
                "allow_reject": bool(task.step.allow_reject or task.step.is_final),
                # X7.2: the gates of the step (the CRO's decision waits for the visit and the
                # checklists); the officer sees why a button is closed
                "gate_failures": approvals.gate_failures(app, task.step),
            }
            if task
            else None
        )
        # who it waits for, when it is not this officer (B-151)
        data["waiting_for"] = approval_selectors.waiting_for(app)
        return Response(data)
