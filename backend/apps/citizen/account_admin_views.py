"""Citizen accounts for officers (X9.3): ``/api/v1/iam/citizen-accounts/``.

Reading needs ``page.citizen_accounts``; each change needs its own ``citizen_account.*``
permission. A NID is searched with a **POST body** (``search/``); a NID in the query string is
refused. Staff accounts are never listed (404). Every change goes through
``citizen.account_admin`` (Keycloak and the database in step, audited, rate-limited).
"""

import csv
from typing import Any, cast

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import audit, pii, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam import contact
from apps.iam.enums import OtpChannel
from apps.iam.models import User
from apps.notify.event_names import NAMES
from apps.person.models import Person

from . import account_admin as admin
from . import account_admin_selectors as sel

PAGE = "page.citizen_accounts"
EXPORT_LIMIT = 5000


def _user(request: Request) -> User:
    return cast(User, request.user)


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"  # carries a one-time temporary password
    return response


# ------------------------------------------------------------------ input


def _event_name(code: str) -> dict[str, str]:
    bn, en = NAMES.get(code, (code, code))
    return {"event_bn": bn, "event_en": en}


class FilterInput(serializers.Serializer[Any]):
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    status = serializers.ChoiceField(choices=sel.STATUSES, required=False, allow_blank=True)
    # ``source`` is the query parameter's name; the serializer base class types it differently
    source = serializers.ChoiceField(  # type: ignore[assignment]
        choices=sel.SOURCES, required=False, allow_blank=True
    )
    created_from = serializers.DateField(required=False, allow_null=True)
    created_to = serializers.DateField(required=False, allow_null=True)


class SearchInput(FilterInput):
    nid = serializers.CharField(required=False, allow_blank=True, max_length=20)


class EditProfileInput(serializers.Serializer[Any]):
    name_bn = serializers.CharField(required=False, max_length=150)
    name_en = serializers.CharField(required=False, allow_blank=True, max_length=150)
    present_address = serializers.CharField(required=False, allow_blank=True, max_length=500)
    date_of_birth = serializers.DateField(required=False)


class EditLoginInput(serializers.Serializer[Any]):
    mobile = serializers.CharField(required=False, allow_blank=True, max_length=30)
    email = serializers.CharField(required=False, allow_blank=True, max_length=254)
    username = serializers.CharField(required=False, allow_blank=True, max_length=100)
    reason = serializers.CharField(max_length=300, allow_blank=True)


class ResetLinkInput(serializers.Serializer[Any]):
    channel = serializers.ChoiceField(choices=[OtpChannel.SMS.value, OtpChannel.EMAIL.value])


class ReasonInput(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=300, allow_blank=True)


class RelinkInput(serializers.Serializer[Any]):
    person_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=300, allow_blank=True)


# ------------------------------------------------------------------ output


def _person_block(person: Person | None, *, link_verified: bool) -> dict[str, Any] | None:
    if person is None:
        return None
    photo_url = ""
    photo = person.photo_file if person.photo_file_id else None
    if photo is not None:
        try:
            photo_url, _ = storage.presign_get(photo.object_key, photo.original_name)
        except Exception:  # the page still opens when the object store is away
            photo_url = ""
    return {
        "id": str(person.pk),
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "nid": pii.plain_nid(person),  # in full for staff (ADR-X01)
        "nid_verify_status": person.nid_verify_status,
        "date_of_birth": person.date_of_birth,
        "present_address": person.present_address,
        "permanent_address": person.permanent_address,
        "mobile": person.mobile,
        "email": person.email,
        "photo_url": photo_url,
        "link_verified": link_verified,
    }


def _summary(user: User, counter_ids: set[str]) -> dict[str, Any]:
    person = user.person
    return {
        "id": str(user.pk),
        "name_bn": user.full_name_bn or (person.name_bn if person else ""),
        "name_en": user.full_name_en or (person.name_en if person else ""),
        "mobile": user.phone,
        "email": user.email if contact.has_real_email(user.email) else "",
        "is_active": user.is_active,
        "person_linked": person is not None,
        "link_verified": user.person_link_verified,
        "source": sel.source_of(user, counter_ids),
        "created_at": user.created_at,
        "last_login": user.last_login,
    }


def _detail(user: User) -> dict[str, Any]:
    proofs = sel.contact_proofs(user)
    kc = admin.keycloak_state(user)
    return {
        **_summary(user, sel.counter_made_ids()),
        "preferred_language": user.preferred_language,
        "username": kc.get("username", ""),
        "email_verified": bool(kc.get("email_verified")) or proofs["email_verified_by_code"],
        "mobile_verified": proofs["mobile_verified"],
        "verified_by_officer": proofs["verified_by_officer"],
        "keycloak": kc,
        "person": _person_block(user.person, link_verified=user.person_link_verified),
    }


def _rows_of(items: Any, build: Any) -> list[dict[str, Any]]:
    return [build(i) for i in items]


# ------------------------------------------------------------------ the view set


def _csv_safe(value: Any) -> Any:
    """A cell that starts with = + - @ is read as a formula by a spreadsheet; a citizen chooses
    their own name, so prefix such a cell with an apostrophe."""
    text = str(value or "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


class CitizenAccountViewSet(viewsets.GenericViewSet[User]):
    """The list, the profile and its tabs, and the actions."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": PAGE,
        "search": PAGE,
        "export": PAGE,
        "retrieve": PAGE,
        "applications": PAGE,
        "licences": PAGE,
        "vehicles": PAGE,
        "invoices": PAGE,
        "payments": PAGE,
        "cases": PAGE,
        "messages": PAGE,
        "sms": PAGE,
        "history": PAGE,
        "edit_profile": "citizen_account.edit_profile",
        "edit_login": "citizen_account.edit_login",
        "reset_link": "citizen_account.reset_password",
        "temporary_password": "citizen_account.set_password",
        "lock": "citizen_account.lock",
        "unlock": "citizen_account.lock",
        "logout": "citizen_account.logout",
        "relink": "citizen_account.relink",
    }
    lookup_value_regex = "[0-9a-f-]{36}"
    serializer_class = FilterInput  # only for the OpenAPI schema; each action parses its own body

    def get_queryset(self) -> Any:
        return sel.account_queryset().order_by("-created_at", "email")

    def _account(self) -> User:
        return admin.get_account(self.kwargs["pk"])

    # ---- the list

    @staticmethod
    def _is_mobile(text: str) -> bool:
        try:
            return bool(contact.normalise_mobile(text))
        except contact.ContactError:
            return False

    def _refuse_nid_in_query(self, request: Request) -> None:
        if any(key.lower() in {"nid", "nid_number", "national_id"} for key in request.query_params):
            raise BusinessRuleError.from_code("NID_IN_QUERY", status=400)
        q = request.query_params.get("q", "").strip()
        if q.isdigit() and len(q) in (10, 13, 17) and not self._is_mobile(q):
            # a NID typed into the free-text box (a mobile number of the same length is no NID)
            raise BusinessRuleError.from_code("NID_IN_QUERY", status=400)

    def _page(self, qs: Any) -> Response:
        counter_ids = sel.counter_made_ids()
        page = self.paginate_queryset(qs)
        rows = [_summary(u, counter_ids) for u in (page if page is not None else qs)]
        return self.get_paginated_response(rows) if page is not None else Response(rows)

    @extend_schema(parameters=[FilterInput], responses={200: dict})
    def list(self, request: Request) -> Response:
        self._refuse_nid_in_query(request)
        f = FilterInput(data=request.query_params)
        f.is_valid(raise_exception=True)
        data = f.validated_data
        qs = sel.filtered(
            sel.search(self.get_queryset(), data.get("q", "")),
            status=data.get("status", ""),
            source=data.get("source", ""),
            created_from=data.get("created_from"),
            created_to=data.get("created_to"),
        )
        return self._page(qs)

    @extend_schema(request=SearchInput, responses={200: dict})
    @action(detail=False, methods=["post"], url_path="search")
    def search(self, request: Request) -> Response:
        """The search that may carry a NID: the number travels in the body, never in the URL."""
        f = SearchInput(data=request.data)
        f.is_valid(raise_exception=True)
        data = f.validated_data
        qs = self.get_queryset()
        if data.get("nid"):
            qs = sel.by_nid(qs, data["nid"])
        qs = sel.filtered(
            sel.search(qs, data.get("q", "")),
            status=data.get("status", ""),
            source=data.get("source", ""),
            created_from=data.get("created_from"),
            created_to=data.get("created_to"),
        )
        return self._page(qs)

    @extend_schema(parameters=[FilterInput], responses={200: dict})
    @action(detail=False, methods=["get"], url_path="export")
    def export(self, request: Request) -> HttpResponse:
        """The filtered list as a CSV file (staff see the contacts in full, ADR-X01)."""
        self._refuse_nid_in_query(request)
        f = FilterInput(data=request.query_params)
        f.is_valid(raise_exception=True)
        data = f.validated_data
        qs = sel.filtered(
            sel.search(self.get_queryset(), data.get("q", "")),
            status=data.get("status", ""),
            source=data.get("source", ""),
            created_from=data.get("created_from"),
            created_to=data.get("created_to"),
        )
        counter_ids = sel.counter_made_ids()
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="citizen-accounts.csv"'
        response.write("﻿")  # so a spreadsheet opens the Bangla names correctly
        out = csv.writer(response)
        out.writerow(
            ["id", "name_bn", "name_en", "mobile", "email", "status", "source", "created_at"]
        )
        count = 0
        for user in qs[:EXPORT_LIMIT]:
            row = _summary(user, counter_ids)
            out.writerow(
                [
                    row["id"],
                    _csv_safe(row["name_bn"]),
                    _csv_safe(row["name_en"]),
                    row["mobile"],
                    _csv_safe(row["email"]),
                    "ACTIVE" if row["is_active"] else "LOCKED",
                    row["source"],
                    row["created_at"].isoformat(),
                ]
            )
            count += 1
        audit.record(
            actor=_user(request),
            action=AuditAction.EXPORT,
            entity="iam.user",
            entity_id="citizen-accounts",
            after={"action": "citizen_accounts_export", "rows": count},
            request=request,
        )
        return response

    # ---- the profile and its tabs

    @extend_schema(responses={200: dict})
    def retrieve(self, request: Request, pk: str) -> Response:
        return Response(_detail(self._account()))

    def _tab(self, items: Any, build: Any) -> Response:
        page = self.paginate_queryset(items)
        rows = _rows_of(page if page is not None else items, build)
        return self.get_paginated_response(rows) if page is not None else Response(rows)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="applications")
    def applications(self, request: Request, pk: str) -> Response:
        user = self._account()
        return self._tab(
            sel.applications(user, _user(request)), lambda a: sel.application_row(a, user)
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="licences")
    def licences(self, request: Request, pk: str) -> Response:
        return self._tab(
            sel.licences(self._account()),
            lambda lic: {
                "id": str(lic.pk),
                "licence_no": lic.licence_no,
                "kind": lic.kind,
                "status": lic.status,
                "valid_until": lic.valid_until,
            },
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="vehicles")
    def vehicles(self, request: Request, pk: str) -> Response:
        """Vehicles owned and driven now, in one list with a ``relation`` column."""
        groups = sel.vehicles(self._account(), _user(request))

        def build(v: Any, relation: str) -> dict[str, Any]:
            return {
                "id": str(v.pk),
                "chassis_no": v.chassis_no,
                "status": v.status,
                "relation": relation,
                "link": f"/vehicles/{v.pk}",
            }

        rows = [build(v, "OWNER") for v in groups["owned"]] + [
            build(v, "DRIVER") for v in groups["driven"]
        ]
        return Response({"count": len(rows), "results": rows})

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="invoices")
    def invoices(self, request: Request, pk: str) -> Response:
        user = self._account()
        response = self._tab(
            sel.invoices(user, _user(request)),
            lambda i: {
                "id": str(i.pk),
                "invoice_no": i.invoice_no,
                "kind": i.kind,
                "status": i.status,
                "total": str(i.total),
                "issue_date": i.issue_date,
                "due_date": i.due_date,
            },
        )
        response.data["dues"] = sel.dues(user, _user(request))
        return response

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="payments")
    def payments(self, request: Request, pk: str) -> Response:
        return self._tab(
            sel.payments(self._account(), _user(request)),
            lambda p: {
                "id": str(p.pk),
                "payment_no": p.payment_no,
                "invoice_no": p.invoice.invoice_no,
                "channel": p.channel,
                "status": p.status,
                "amount": str(p.amount),
                "paid_at": p.paid_at,
            },
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="cases")
    def cases(self, request: Request, pk: str) -> Response:
        return self._tab(
            sel.cases(self._account()),
            lambda c: {
                "id": str(c.pk),
                "case_no": c.case_no,
                "status": c.status,
                "offence": c.offence_type.name_en if c.offence_type_id else "",
                "offence_bn": c.offence_type.name_bn if c.offence_type_id else "",
                "fine_amount": str(c.fine_amount),
                "filed_at": c.filed_at,
            },
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="messages")
    def messages(self, request: Request, pk: str) -> Response:
        """The e-mails, in-app messages and pushes sent to the account."""
        return self._tab(
            sel.messages(self._account()),
            lambda m: {
                "id": str(m.pk),
                "event_code": m.event_code,
                **_event_name(m.event_code),
                "channel": m.channel,
                "status": m.status,
                "subject": m.subject,
                "to": m.to_address,
                "created_at": m.created_at,
            },
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="sms")
    def sms(self, request: Request, pk: str) -> Response:
        """The SMS log rows of the account. A one-time code's row never shows its text."""
        return self._tab(
            sel.sms_messages(self._account()),
            lambda s: {
                "id": s.pk,
                "event_code": s.event_code or s.purpose,
                "status": s.status,
                "to": s.to_number,
                "text": "" if s.is_otp else s.text,
                "is_otp": s.is_otp,
                "created_at": s.created_at,
            },
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request: Request, pk: str) -> Response:
        return self._tab(
            sel.history(self._account()),
            lambda r: {
                "id": r.pk,
                "at": r.at,
                "actor": (r.actor_user.full_name_en or r.actor_user.email) if r.actor_user else "",
                "action": (r.after or {}).get("action") or r.action,
                "entity": r.entity,
                "before": audit.open_sealed(r.before),
                "after": audit.open_sealed(r.after),
            },
        )

    # ---- the actions

    @extend_schema(request=EditProfileInput, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="edit-profile")
    def edit_profile(self, request: Request, pk: str) -> Response:
        body = EditProfileInput(data=request.data)
        body.is_valid(raise_exception=True)
        user = admin.edit_profile(
            actor=_user(request),
            user=self._account(),
            name_bn=body.validated_data.get("name_bn"),
            name_en=body.validated_data.get("name_en"),
            present_address=body.validated_data.get("present_address"),
            date_of_birth=body.validated_data.get("date_of_birth"),
            request=request,
        )
        return Response(_detail(user))

    @extend_schema(request=EditLoginInput, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="edit-login")
    def edit_login(self, request: Request, pk: str) -> Response:
        body = EditLoginInput(data=request.data)
        body.is_valid(raise_exception=True)
        user = admin.change_login(
            actor=_user(request),
            user=self._account(),
            mobile=body.validated_data.get("mobile"),
            email=body.validated_data.get("email"),
            username=body.validated_data.get("username"),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(_detail(user))

    @extend_schema(request=ResetLinkInput, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="reset-link")
    def reset_link(self, request: Request, pk: str) -> Response:
        body = ResetLinkInput(data=request.data)
        body.is_valid(raise_exception=True)
        admin.send_reset_link(
            actor=_user(request),
            user=self._account(),
            channel=body.validated_data["channel"],
            request=request,
        )
        return Response({"sent": True, "channel": body.validated_data["channel"]})

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="temporary-password")
    def temporary_password(self, request: Request, pk: str) -> Response:
        """The temporary password is in this answer and nowhere else: not stored, not logged."""
        password = admin.set_temporary_password(
            actor=_user(request), user=self._account(), request=request
        )
        return _no_store(Response({"temporary_password": password}))

    @extend_schema(request=ReasonInput, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="lock")
    def lock(self, request: Request, pk: str) -> Response:
        body = ReasonInput(data=request.data)
        body.is_valid(raise_exception=True)
        user = admin.lock(
            actor=_user(request),
            user=self._account(),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(_detail(user))

    @extend_schema(request=ReasonInput, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="unlock")
    def unlock(self, request: Request, pk: str) -> Response:
        body = ReasonInput(data=request.data)
        body.is_valid(raise_exception=True)
        user = admin.unlock(
            actor=_user(request),
            user=self._account(),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(_detail(user))

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="logout")
    def logout(self, request: Request, pk: str) -> Response:
        admin.logout_all(actor=_user(request), user=self._account(), request=request)
        return Response({"logged_out": True})

    @extend_schema(request=RelinkInput, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="relink")
    def relink(self, request: Request, pk: str) -> Response:
        body = RelinkInput(data=request.data)
        body.is_valid(raise_exception=True)
        person = get_object_or_404(Person, pk=body.validated_data["person_id"])
        user = admin.relink(
            actor=_user(request),
            user=self._account(),
            person=person,
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(_detail(admin.get_account(user.pk)))
