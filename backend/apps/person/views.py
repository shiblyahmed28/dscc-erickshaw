"""Person API (docs/API.md `person`): registry, lookup, reveal, verification, documents, training.

Persons are a city-wide master (no zone scope, RBAC.md): lists show only non-sensitive columns and
serializers mask the NID and mobile. The plain NID is returned only by ``reveal-nid`` (audited).
Lookup is a POST so the NID never appears in a URL or an access log.
"""

from typing import Any, cast

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import storage
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.permissions import HasPermission
from apps.iam.models import User
from apps.workflow.enums import Channel

from . import selectors, serializers, services
from .licences import apply_driver_licence
from .models import DriverCard, DriverLicence, Person, PersonDocument

READ = ("page.owners", "page.drivers")
REVEAL_SECONDS = 30


def _flag(value: str | None) -> bool | None:
    if value is None or value == "":
        return None
    return str(value).lower() in {"1", "true", "yes"}


def _person_data(request: Request, person: Person) -> dict[str, Any]:
    fresh = selectors.person_queryset().get(pk=person.pk)
    return cast(
        dict[str, Any], serializers.PersonDetailSerializer(fresh, context={"request": request}).data
    )


def _user(request: Request) -> User:
    return cast(User, request.user)


class _PersonListMixin(viewsets.GenericViewSet):
    """Shared query-string filters (never the NID: see ``selectors.search_persons``)."""

    fixed: dict[str, bool] = {}

    def get_queryset(self) -> QuerySet[Person]:
        q = self.request.query_params
        return selectors.search_persons(
            q=q.get("q", ""),
            is_owner=self.fixed.get("is_owner", _flag(q.get("is_owner"))),
            is_driver=self.fixed.get("is_driver", _flag(q.get("is_driver"))),
            verify_status=q.get("verify_status", ""),
            ward=q.get("ward", ""),
            over_limit=_flag(q.get("over_limit")),
        )


class PersonViewSet(_PersonListMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    permission_classes = [HasPermission]
    permission_map = {
        "list": READ,
        "retrieve": READ,
        "create": "person.create",
        "partial_update": "person.edit",
        "lookup": (*READ, "person.create"),
        "similar": (*READ, "person.create"),
        "reveal_nid": "person.view_full_nid",
        "verify_nid": "person.verify_nid",
        "relink_account": "person.verify_nid",
        "nid_check": "person.nid_verify",
        "nid_checks": READ,
        "profiles": "person.edit",
        "documents": READ,
        "add_document": ("person.edit", "person.create"),
        "verify_document": "person.verify_nid",
        "training": READ,
        "add_training": "person.edit",
    }

    def get_serializer_class(self) -> Any:
        return (
            serializers.PersonListSerializer
            if self.action == "list"
            else serializers.PersonDetailSerializer
        )

    @extend_schema(
        request=serializers.PersonCreateSerializer,
        responses={201: serializers.PersonDetailSerializer},
    )
    def create(self, request: Request) -> Response:
        ser = serializers.PersonCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        person = services.create_person(
            actor=_user(request),
            nid=data.pop("nid", None) or None,
            as_owner=data.pop("as_owner"),
            as_driver=data.pop("as_driver"),
            request=request,
            **data,
        )
        return Response(_person_data(request, person), status=status.HTTP_201_CREATED)

    @extend_schema(
        request=serializers.PersonUpdateSerializer, responses=serializers.PersonDetailSerializer
    )
    def partial_update(self, request: Request, pk: str) -> Response:
        ser = serializers.PersonUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        person = services.update_person(
            actor=_user(request),
            person=self.get_object(),
            nid=data.pop("nid", None),
            reason=data.pop("reason", ""),
            request=request,
            **data,
        )
        return Response(_person_data(request, person))

    @extend_schema(
        request=serializers.NidLookupSerializer, responses=serializers.PersonDetailSerializer
    )
    @action(detail=False, methods=["post"])
    def lookup(self, request: Request) -> Response:
        ser = serializers.NidLookupSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        person = selectors.lookup_by_nid(ser.validated_data["nid"])
        if person is None:
            bn, en = message_pair("PERSON_NOT_FOUND")
            raise BusinessRuleError("PERSON_NOT_FOUND", bn, en, status=404)
        return Response(_person_data(request, person))

    @extend_schema(request=serializers.SimilarSerializer, responses={200: dict})
    @action(detail=False, methods=["post"], pagination_class=None)
    def similar(self, request: Request) -> Response:
        """Existing people who look like the one being added (same name and birth date, or the
        same mobile): a hint for entries without a NID."""
        ser = serializers.SimilarSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        rows = selectors.similar_persons(**ser.validated_data)
        return Response(
            serializers.PersonListSerializer(rows, many=True, context={"request": request}).data
        )

    @extend_schema(request=serializers.RevealSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="reveal-nid")
    def reveal_nid(self, request: Request, pk: str) -> Response:
        ser = serializers.RevealSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        nid = services.reveal_nid(
            actor=_user(request),
            person=self.get_object(),
            reason=ser.validated_data["reason"],
            request=request,
        )
        response = Response({"nid": nid, "expires_in": REVEAL_SECONDS})
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(request=None, responses=serializers.PersonDetailSerializer)
    @action(detail=True, methods=["post"], url_path="verify-nid")
    def verify_nid(self, request: Request, pk: str) -> Response:
        person = services.verify_nid(
            actor=_user(request), person=self.get_object(), request=request
        )
        return Response(_person_data(request, person))

    @extend_schema(request=serializers.RelinkAccountSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="relink-account")
    def relink_account(self, request: Request, pk: str) -> Response:
        """W2.1: move a citizen account to this person (wrong NID at set-up). Needs a reason."""
        from apps.iam.services import citizen_accounts

        body = serializers.RelinkAccountSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        account = get_object_or_404(User, pk=body.validated_data["user_id"], user_type="CITIZEN")
        if account.person_id and not (
            self.filter_queryset(self.get_queryset()).filter(pk=account.person_id).exists()
        ):
            # the account belongs to a person outside this officer's scope
            raise NotFound()
        citizen_accounts.relink_person(
            actor=_user(request),
            user=account,
            person=self.get_object(),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response({"user_id": str(account.pk), "person_id": str(pk)})

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="nid-check")
    def nid_check(self, request: Request, pk: str) -> Response:
        """ "Verify NID": compare with the NID service (advisory; R3.3)."""
        return Response(
            services.check_nid(actor=_user(request), person=self.get_object(), request=request)
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="nid-checks", pagination_class=None)
    def nid_checks(self, request: Request, pk: str) -> Response:
        """The last checks of this person, newest first (result and differing field names only)."""
        rows = selectors.recent_nid_checks(self.get_object())
        return Response(serializers.NidCheckSerializer(rows, many=True).data)

    @extend_schema(
        request=serializers.ProfilesSerializer, responses=serializers.PersonDetailSerializer
    )
    @action(detail=True, methods=["post"])
    def profiles(self, request: Request, pk: str) -> Response:
        ser = serializers.ProfilesSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        person = self.get_object()
        if ser.validated_data["owner"]:
            services.ensure_owner_profile(actor=_user(request), person=person, request=request)
        if ser.validated_data["driver"]:
            services.ensure_driver_profile(actor=_user(request), person=person, request=request)
        return Response(_person_data(request, person))

    # -- documents
    @extend_schema(responses=serializers.DocumentSerializer(many=True))
    @action(detail=True, methods=["get"], url_path="documents", pagination_class=None)
    def documents(self, request: Request, pk: str) -> Response:
        rows = self.get_object().documents.select_related("file")
        return Response(serializers.DocumentSerializer(rows, many=True).data)

    @extend_schema(
        request=serializers.DocumentCreateSerializer,
        responses={201: serializers.DocumentSerializer},
    )
    @documents.mapping.post
    def add_document(self, request: Request, pk: str) -> Response:
        ser = serializers.DocumentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        doc = services.add_document(
            actor=_user(request),
            person=self.get_object(),
            doc_type=ser.validated_data["doc_type"],
            file_id=ser.validated_data["file_id"],
            request=request,
        )
        return Response(serializers.DocumentSerializer(doc).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=serializers.DocumentVerifySerializer, responses=serializers.DocumentSerializer
    )
    @action(
        detail=True,
        methods=["post"],
        url_path=r"documents/(?P<doc_id>[0-9a-f-]{36})/verify",
    )
    def verify_document(self, request: Request, pk: str, doc_id: str) -> Response:
        person = self.get_object()
        document = get_object_or_404(
            PersonDocument.objects.select_related("file"), pk=doc_id, person=person
        )
        ser = serializers.DocumentVerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        document = services.verify_document(
            actor=_user(request),
            document=document,
            status=ser.validated_data["status"],
            remarks=ser.validated_data.get("remarks", ""),
            request=request,
        )
        return Response(serializers.DocumentSerializer(document).data)

    # -- training
    @extend_schema(responses=serializers.TrainingSerializer(many=True))
    @action(detail=True, methods=["get"], url_path="training", pagination_class=None)
    def training(self, request: Request, pk: str) -> Response:
        return Response(
            serializers.TrainingSerializer(self.get_object().training_records.all(), many=True).data
        )

    @extend_schema(
        request=serializers.TrainingCreateSerializer,
        responses={201: serializers.TrainingSerializer},
    )
    @training.mapping.post
    def add_training(self, request: Request, pk: str) -> Response:
        ser = serializers.TrainingCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        record = services.add_training_record(
            actor=_user(request),
            person=self.get_object(),
            provider=d["provider"],
            course=d["course"],
            completed_on=d["completed_on"],
            certificate_no=d.get("certificate_no", ""),
            file_id=d.get("file_id"),
            request=request,
        )
        return Response(serializers.TrainingSerializer(record).data, status=status.HTTP_201_CREATED)


class OwnerViewSet(_PersonListMixin, mixins.ListModelMixin):
    """``GET /person/owners/``: persons with an owner profile."""

    permission_classes = [HasPermission]
    permission_map = {"list": "page.owners"}
    serializer_class = serializers.PersonListSerializer
    fixed = {"is_owner": True}


class DriverViewSet(_PersonListMixin, mixins.ListModelMixin, mixins.UpdateModelMixin):
    """``GET /person/drivers/`` and ``PATCH /person/drivers/{person_id}/`` (driver profile)."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": "page.drivers",
        "partial_update": "person.edit",
        "issue_card": "driver.issue_card",
        "card_pdf": "page.drivers",
        "apply_licence": "driver.apply_licence",
        "licence_pdf": "page.drivers",
    }
    serializer_class = serializers.DriverListSerializer
    fixed = {"is_driver": True}

    @extend_schema(
        request=serializers.DriverProfileWriteSerializer, responses=serializers.DriverListSerializer
    )
    def partial_update(self, request: Request, pk: str) -> Response:
        ser = serializers.DriverProfileWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        person = self.get_object()
        services.update_driver_profile(
            actor=_user(request), person=person, request=request, **ser.validated_data
        )
        fresh = selectors.person_queryset().get(pk=person.pk)
        return Response(serializers.DriverListSerializer(fresh, context={"request": request}).data)

    update = partial_update

    @extend_schema(
        request=serializers.IssueCardSerializer, responses={201: serializers.DriverCardSerializer}
    )
    @action(detail=True, methods=["post"], url_path="issue-card")
    def issue_card(self, request: Request, pk: str) -> Response:
        ser = serializers.IssueCardSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        card = services.issue_driver_card(
            actor=_user(request),
            person=self.get_object(),
            reason=ser.validated_data["reason"],
            previous_status=ser.validated_data["previous_status"],
            request=request,
        )
        return Response(serializers.DriverCardSerializer(card).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="card-pdf", pagination_class=None)
    def card_pdf(self, request: Request, pk: str) -> Response:
        """A 5-minute link to the PDF of the active card (``?version=`` for an older one)."""
        person = self.get_object()
        cards = DriverCard.objects.filter(driver_profile__person=person).select_related("file")
        version = request.query_params.get("version")
        card = (
            cards.filter(version=version).first()
            if version
            else cards.filter(status="ACTIVE").first()
        )
        if card is None or card.file is None:
            bn, en = message_pair("CARD_NOT_FOUND")
            raise BusinessRuleError("CARD_NOT_FOUND", bn, en, status=404)
        url, expires = storage.presign_get(card.file.object_key, card.file.original_name)
        return Response(
            {
                "url": url,
                "expires_at": expires.isoformat(),
                "card_no": card.card_no,
                "version": card.version,
                "status": card.status,
            }
        )

    @extend_schema(
        request=serializers.ApplyLicenceSerializer,
        responses={201: serializers.ApplicationSerializer},
    )
    @action(detail=True, methods=["post"], url_path="apply-licence")
    def apply_licence(self, request: Request, pk: str) -> Response:
        """Apply for a driver licence: creates a DRIVER_CARD application (DLC number) and starts
        the officer verification policy."""
        ser = serializers.ApplyLicenceSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = apply_driver_licence(
            actor=_user(request),
            person=self.get_object(),
            data=ser.validated_data,
            channel=Channel.COUNTER,
            request=request,
        )
        return Response(serializers.ApplicationSerializer(app).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="licence-pdf", pagination_class=None)
    def licence_pdf(self, request: Request, pk: str) -> Response:
        """A 5-minute link to the PDF of the active driver licence."""
        person = self.get_object()
        profile = getattr(person, "driver_profile", None)
        if profile is None:
            bn, en = message_pair("DRIVER_PROFILE_NOT_FOUND")
            raise BusinessRuleError("DRIVER_PROFILE_NOT_FOUND", bn, en, status=404)
        licence = (
            DriverLicence.objects.filter(driver_profile=profile, status="ACTIVE")
            .select_related("file")
            .first()
        )
        if licence is None or licence.file is None:
            bn, en = message_pair("LICENCE_NOT_FOUND")
            raise BusinessRuleError("LICENCE_NOT_FOUND", bn, en, status=404)
        url, expires = storage.presign_get(licence.file.object_key, licence.file.original_name)
        return Response(
            {
                "url": url,
                "expires_at": expires.isoformat(),
                "licence_no": licence.licence_no,
                "status": licence.status,
                "expiry_date": licence.expiry_date.isoformat(),
            }
        )
