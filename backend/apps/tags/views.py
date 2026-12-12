"""API of the tag registry (X13.1): ``/api/v1/tags/``.

Batches, tags and events for administrators (``tags.view``, ``tags.manage_batches``, ``tags.block``)
and the check of a tap or a read (``tags.verify``). The registry is not zone data: a tag has no zone
until X13.2 and X13.3 bind it to a chassis or a plate, and those endpoints scope by zone. Every
write
is in ``services`` and audited.
"""

from typing import Any

from django.db.models import Q
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.throttles import _RateInSeconds

from . import chips, keys, plates, readers, selectors, services, supplier, verification, watch
from .enums import OPEN_WATCH_STATUSES, TagKind
from .models import ChipAllocation, ChipReplacement, PlateOrder, Reader, Tag, TagBatch, WatchEvent
from .serializers import (
    TagAllocationInput,
    TagAllocationListSerializer,
    TagAllocationSerializer,
    TagBatchInput,
    TagBatchSerializer,
    TagCheckSerializer,
    TagChipCheckSerializer,
    TagChipInstallInput,
    TagEventSerializer,
    TagManifestInput,
    TagOldPlateSerializer,
    TagOptionsSerializer,
    TagPlateBindInput,
    TagPlateCheckInput,
    TagPlateCheckSerializer,
    TagPlateFitInput,
    TagPlateOrderInput,
    TagPlateOrderSerializer,
    TagReaderCredentialSerializer,
    TagReaderInput,
    TagReaderSerializer,
    TagReadResultSerializer,
    TagReasonInput,
    TagRecordSerializer,
    TagReplacementDecisionInput,
    TagReplacementRequestInput,
    TagReplacementSerializer,
    TagSimulatorInput,
    TagUrlInput,
    TagVerifyNfcInput,
    TagVerifyUhfInput,
    TagWatchCaseSerializer,
    TagWatchEventSerializer,
    TagWatchNoteInput,
)

VIEW = "tags.view"
MANAGE = "tags.manage_batches"
BLOCK = "tags.block"
VERIFY = "tags.verify"
ALLOCATE = "tags.allocate"
INSTALL = "tags.install"
PLATE_DESK = "tags.plate_desk"
MAX_MANIFEST_BYTES = 8 * 1024 * 1024


class ReaderIPThrottle(_RateInSeconds):
    """Requests with no valid reader behind them cost the server a signature check: 600 a minute
    per address (a reader's own limit is the ``READER_RATE_PER_MINUTE`` setting)."""

    scope = "reader_ip"
    rate = "600/60"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class OptionsView(APIView):
    """What the batch form offers: the kinds, the key ids and the suppliers of the key file (names
    only, never a key)."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses={200: TagOptionsSerializer})
    def get(self, request: Request) -> Response:
        try:
            store = keys.get_store()
            ids, suppliers, ready = store.key_ids(), store.supplier_ids(), True
        except keys.TagKeyError:
            ids, suppliers, ready = [], [], False
        return Response(
            {
                "kinds": list(TagKind.values),
                "key_ids": ids,
                "suppliers": suppliers,
                "keys_configured": ready and bool(ids),
                "simulator": keys.simulator_enabled(),
            }
        )


class BatchViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": VIEW,
        "retrieve": VIEW,
        "create": MANAGE,
        "export": MANAGE,
        "import_manifest": MANAGE,
        "close": MANAGE,
    }
    serializer_class = TagBatchSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return TagBatch.objects.none()
        p = self.request.query_params
        return selectors.batches(
            q=p.get("q", ""), status=p.get("status", ""), kind=p.get("kind", "")
        )

    @extend_schema(request=TagBatchInput, responses={201: TagBatchSerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        body = TagBatchInput(data=request.data)
        body.is_valid(raise_exception=True)
        batch = services.create_batch(actor=request.user, **body.validated_data)
        return Response(
            TagBatchSerializer(self.get_queryset().get(pk=batch.pk)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=None, responses={200: OpenApiTypes.BINARY})
    @action(detail=True, methods=["post"], url_path="export")
    def export(self, request: Request, pk: Any = None) -> HttpResponse:
        batch = self.get_object()
        data = services.export_batch(actor=request.user, batch=batch, host=supplier.host())
        response = HttpResponse(data, content_type="application/json")
        response["Content-Disposition"] = f'attachment; filename="{batch.batch_no}-encoding.json"'
        return response

    @extend_schema(request=TagManifestInput, responses={200: TagBatchSerializer})
    @action(
        detail=True,
        methods=["post"],
        url_path="import-manifest",
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def import_manifest(self, request: Request, pk: Any = None) -> Response:
        batch = self.get_object()
        body = TagManifestInput(data=request.data)
        body.is_valid(raise_exception=True)
        upload = body.validated_data["file"]
        if upload.size > MAX_MANIFEST_BYTES:
            raise BusinessRuleError.from_code("TAG_MANIFEST_INVALID")
        result = services.import_manifest(actor=request.user, batch=batch, data=upload.read())
        out = TagBatchSerializer(self.get_queryset().get(pk=result.batch.pk)).data
        return Response(
            {
                **out,
                "created": result.created,
                "personalised": result.personalised,
                "already": result.already,
            }
        )

    @extend_schema(request=None, responses={200: TagBatchSerializer})
    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request: Request, pk: Any = None) -> Response:
        batch = services.close_batch(actor=request.user, batch=self.get_object())
        return Response(TagBatchSerializer(self.get_queryset().get(pk=batch.pk)).data)


class TagViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {"list": VIEW, "retrieve": VIEW, "block": BLOCK, "unblock": BLOCK}
    serializer_class = TagRecordSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return Tag.objects.none()
        p = self.request.query_params
        return selectors.tags(
            q=p.get("q", ""),
            kind=p.get("kind", ""),
            status=p.get("status", ""),
            batch=p.get("batch", ""),
            bound=p.get("bound", ""),
        )

    @extend_schema(request=TagReasonInput, responses={200: TagRecordSerializer})
    @action(detail=True, methods=["post"])
    def block(self, request: Request, pk: Any = None) -> Response:
        body = TagReasonInput(data=request.data)
        body.is_valid(raise_exception=True)
        tag = services.block(
            actor=request.user, tag=self.get_object(), reason=body.validated_data["reason"]
        )
        return Response(TagRecordSerializer(self.get_queryset().get(pk=tag.pk)).data)

    @extend_schema(request=TagReasonInput, responses={200: TagRecordSerializer})
    @action(detail=True, methods=["post"])
    def unblock(self, request: Request, pk: Any = None) -> Response:
        body = TagReasonInput(data=request.data)
        body.is_valid(raise_exception=True)
        tag = services.unblock(
            actor=request.user, tag=self.get_object(), reason=body.validated_data["reason"]
        )
        return Response(TagRecordSerializer(self.get_queryset().get(pk=tag.pk)).data)


class EventViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {"list": VIEW}
    serializer_class = TagEventSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            from .models import TagEvent

            return TagEvent.objects.none()
        return selectors.events(**selectors.event_params(self.request.query_params))


def _context(data: dict[str, Any]) -> verification.Context:
    return verification.Context(
        chassis_id=data.get("chassis_id"),
        plate_id=data.get("plate_id"),
        body_id=data.get("body_id"),
    )


class VerifyNfcView(APIView):
    """``POST {url, chassis_id?, plate_id?, body_id?, place?}``: check the URL a tap mirrored. The
    URL goes in the body, never in a query string (it carries the chip's one-time message)."""

    permission_classes = [HasPermission]
    permission_map = {"post": VERIFY}

    @extend_schema(request=TagVerifyNfcInput, responses={200: TagCheckSerializer})
    def post(self, request: Request) -> Response:
        body = TagVerifyNfcInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        check = verification.verify_nfc(
            d["url"], context=_context(d), actor=request.user, place=d["place"]
        )
        return Response(check.officer_view())


class VerifyUhfView(APIView):
    """``POST {tid?, epc?, challenge?, response?, reader?, ...}``: check one UHF read."""

    permission_classes = [HasPermission]
    permission_map = {"post": VERIFY}

    @extend_schema(request=TagVerifyUhfInput, responses={200: TagCheckSerializer})
    def post(self, request: Request) -> Response:
        body = TagVerifyUhfInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        read = verification.UhfRead(
            tid=d["tid"],
            epc=d["epc"],
            challenge=bytes.fromhex(d["challenge"]) if d.get("challenge") else None,
            response=bytes.fromhex(d["response"]) if d.get("response") else None,
            reader=d["reader"],
        )
        check = verification.verify_uhf(
            read, context=_context(d), actor=request.user, place=d["place"]
        )
        return Response(check.officer_view())


# ---------------------------------------------------------------- X13.2: chassis chips


def _uuid_or_404(value: Any) -> Any:
    from uuid import UUID

    try:
        return UUID(str(value))
    except ValueError:
        raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404) from None


class AllocationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """DSCC's side: issue chips to a manufacturer within a model quota, hand them over, and keep
    the signed record (``tags.allocate``). The sheet is a PDF with a QR per chip."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": ALLOCATE,
        "retrieve": ALLOCATE,
        "create": ALLOCATE,
        "hand_over": ALLOCATE,
        "pdf": ALLOCATE,
    }
    serializer_class = TagAllocationSerializer

    def get_serializer_class(self) -> Any:
        return TagAllocationListSerializer if self.action == "list" else TagAllocationSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return ChipAllocation.objects.none()
        p = self.request.query_params
        return selectors.allocations(
            q=p.get("q", ""), status=p.get("status", ""), with_lines=self.action != "list"
        )

    @extend_schema(request=TagAllocationInput, responses={201: TagAllocationSerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        from apps.fleet.models import ApprovedModel, Manufacturer

        body = TagAllocationInput(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        maker = Manufacturer.objects.filter(pk=data["manufacturer"], is_active=True).first()
        model = ApprovedModel.objects.filter(pk=data["approved_model"], manufacturer=maker).first()
        if maker is None or model is None:
            raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404)
        made = chips.create_allocation(
            actor=request.user,
            maker=maker,
            model=model,
            quantity=data["quantity"],
            note=data["note"],
        )
        fresh = selectors.allocations(with_lines=True).get(pk=made.pk)
        return Response(TagAllocationSerializer(fresh).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={200: TagAllocationSerializer})
    @action(detail=True, methods=["post"], url_path="hand-over")
    def hand_over(self, request: Request, pk: Any = None) -> Response:
        chips.hand_over(actor=request.user, allocation=self.get_object())
        return Response(
            TagAllocationSerializer(selectors.allocations(with_lines=True).get(pk=pk)).data
        )

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["get"], url_path="pdf", pagination_class=None)
    def pdf(self, request: Request, pk: Any = None) -> Response:
        return _pdf_link(self.get_object())


def _pdf_link(allocation: ChipAllocation) -> Response:
    from apps.core import storage

    file = allocation.pdf_file
    if file is None:
        raise BusinessRuleError("FILE_NOT_FOUND", "ফাইল পাওয়া যায়নি।", "File not found.", status=404)
    url, expires = storage.presign_get(file.object_key, file.original_name)
    return Response({"url": url, "expires_at": expires.isoformat()})


class ReplacementViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """DSCC decides the manufacturers' replacement requests (``tags.allocate``)."""

    permission_classes = [HasPermission]
    permission_map = {"list": ALLOCATE, "retrieve": ALLOCATE, "decide": ALLOCATE}
    serializer_class = TagReplacementSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return ChipReplacement.objects.none()
        return selectors.replacements(status=self.request.query_params.get("status", ""))

    @extend_schema(request=TagReplacementDecisionInput, responses={200: TagReplacementSerializer})
    @action(detail=True, methods=["post"])
    def decide(self, request: Request, pk: Any = None) -> Response:
        body = TagReplacementDecisionInput(data=request.data)
        body.is_valid(raise_exception=True)
        row = chips.decide_replacement(
            actor=request.user,
            replacement=self.get_object(),
            approve=body.validated_data["approve"],
            note=body.validated_data["note"],
        )
        return Response(TagReplacementSerializer(selectors.replacements().get(pk=row.pk)).data)


class PortalAllocationViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """The manufacturer's side (``tags.install``): its own allocations, receive, install, ask for a
    replacement. Another maker's chip looks exactly like a chip that does not exist."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": INSTALL,
        "retrieve": INSTALL,
        "receive": INSTALL,
        "pdf": INSTALL,
        "install": INSTALL,
        "replacements": INSTALL,
        "request_replacement": INSTALL,
    }
    serializer_class = TagAllocationSerializer

    def get_serializer_class(self) -> Any:
        return TagAllocationListSerializer if self.action == "list" else TagAllocationSerializer

    def _maker(self) -> Any:
        from apps.fleet.portal_views import maker_of

        return maker_of(self.request)

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return ChipAllocation.objects.none()
        # a prepared allocation is DSCC's own paperwork until it is handed over
        return selectors.allocations(
            maker_id=self._maker().pk,
            status=self.request.query_params.get("status", ""),
            with_lines=self.action != "list",
        ).exclude(status="PREPARED")

    @extend_schema(request=None, responses={200: TagAllocationSerializer})
    @action(detail=True, methods=["post"])
    def receive(self, request: Request, pk: Any = None) -> Response:
        chips.receive(actor=request.user, maker=self._maker(), allocation=self.get_object())
        return Response(TagAllocationSerializer(self.get_queryset().get(pk=pk)).data)

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["get"], url_path="pdf", pagination_class=None)
    def pdf(self, request: Request, pk: Any = None) -> Response:
        return _pdf_link(self.get_object())

    @extend_schema(request=TagChipInstallInput, responses={200: TagAllocationSerializer})
    @action(detail=False, methods=["post"], url_path="install")
    def install(self, request: Request) -> Response:
        body = TagChipInstallInput(data=request.data)
        body.is_valid(raise_exception=True)
        line = chips.install(
            actor=request.user,
            maker=self._maker(),
            url=body.validated_data["url"],
            chassis_no=body.validated_data["chassis_no"],
            photo_id=body.validated_data["photo"],
        )
        return Response(
            TagAllocationSerializer(self.get_queryset().get(pk=line.allocation_id)).data
        )

    @extend_schema(responses={200: TagReplacementSerializer(many=True)})
    @action(detail=False, methods=["get"], url_path="replacements", pagination_class=None)
    def replacements(self, request: Request) -> Response:
        rows = selectors.replacements(maker_id=self._maker().pk)
        return Response(TagReplacementSerializer(rows, many=True).data)

    @extend_schema(request=TagReplacementRequestInput, responses={201: TagReplacementSerializer})
    @action(detail=False, methods=["post"], url_path="replacements/request")
    def request_replacement(self, request: Request) -> Response:
        body = TagReplacementRequestInput(data=request.data)
        body.is_valid(raise_exception=True)
        row = chips.request_replacement(
            actor=request.user,
            maker=self._maker(),
            line_id=body.validated_data["line"],
            reason=body.validated_data["reason"],
        )
        return Response(
            TagReplacementSerializer(selectors.replacements().get(pk=row.pk)).data,
            status=status.HTTP_201_CREATED,
        )


class VehicleChipCheckView(APIView):
    """``POST /tags/vehicles/{id}/chip-check/``: any officer taps the chassis chip from the vehicle
    profile (``tags.verify``). The vehicle must be in the officer's scope."""

    permission_classes = [HasPermission]
    permission_map = {"post": VERIFY}

    @extend_schema(request=TagUrlInput, responses={200: TagChipCheckSerializer})
    def post(self, request: Request, pk: Any) -> Response:
        from apps.fleet import selectors as fleet_selectors

        body = TagUrlInput(data=request.data)
        body.is_valid(raise_exception=True)
        vehicle = fleet_selectors.scope_vehicles(request.user).filter(pk=_uuid_or_404(pk)).first()
        if vehicle is None:
            raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404)
        return Response(
            chips.check_on_road(actor=request.user, vehicle=vehicle, url=body.validated_data["url"])
        )


class SimulatorView(APIView):
    """``POST /tags/simulator/``: fake chips and taps for the browser tests and the demo
    (``tags.manage_batches``). **Refused unless ``TAG_SIMULATOR_ENABLED``**, which the production
    settings refuse to start with (hard rule 18). ``install`` stands in for the manufacturer's
    install on an existing chassis; the real install is ``portal/allocations/install/``."""

    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=TagSimulatorInput, responses={200: dict})
    def post(self, request: Request) -> Response:
        from apps.fleet.models import ChassisMaster

        from . import simulator
        from .enums import BoundType, TagStatus

        simulator.require_enabled()
        body = TagSimulatorInput(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        if data["action"] == "batch":
            batch = simulator.make_batch(
                actor=request.user, kind=TagKind.CHASSIS_CHIP, quantity=data["quantity"]
            )
            rows = batch.tags.order_by("uid")
            return Response(
                {"batch": batch.batch_no, "tags": [{"id": str(t.pk), "uid": t.uid} for t in rows]}
            )
        tag = Tag.objects.filter(pk=data.get("tag"), batch__simulated=True).first()
        if tag is None:
            raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404)
        if data["action"] == "tap":
            if data["bad"] and data["bad"] not in simulator.BAD_TAPS:
                raise BusinessRuleError.from_code("validation")
            return Response({"url": simulator.tap(tag, bad=data["bad"] or None)})
        chassis = ChassisMaster.objects.filter(pk=data.get("chassis")).first()
        if chassis is None:
            raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404)
        if tag.status == TagStatus.PERSONALISED:
            services.issue(actor=request.user, tag=tag, note="simulator")
        services.install(actor=request.user, tag=tag, note="simulator")
        services.bind(
            actor=request.user, tag=tag, bound_type=BoundType.CHASSIS, bound_id=chassis.pk
        )
        return Response({"id": str(tag.pk), "uid": tag.uid, "bound_to": str(chassis.pk)})


# ---------------------------------------------------------------- X13.3: smart plates


def _read_of(data: dict[str, Any]) -> verification.UhfRead:
    return verification.UhfRead(
        tid=data.get("tid", ""),
        epc=data.get("epc", ""),
        challenge=bytes.fromhex(data["challenge"]) if data.get("challenge") else None,
        response=bytes.fromhex(data["response"]) if data.get("response") else None,
        reader="plate desk",
    )


class PlateOrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """The plate desk (``tags.plate_desk``): draw a plate's tags, bind them when the plate arrives
    and run the three-way check when it is fitted. Registrations are limited to the user's scope."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": PLATE_DESK,
        "retrieve": PLATE_DESK,
        "create": PLATE_DESK,
        "bind": PLATE_DESK,
        "fit": PLATE_DESK,
        "pdf": PLATE_DESK,
    }
    serializer_class = TagPlateOrderSerializer

    def get_queryset(self) -> Any:
        from apps.fleet import selectors as fleet_selectors

        if getattr(self, "swagger_fake_view", False):
            return PlateOrder.objects.none()
        qs = PlateOrder.objects.select_related(
            "registration", "nfc_tag", "uhf_tag", "body_tag"
        ).filter(registration__vehicle__in=fleet_selectors.scope_vehicles(self.request.user))
        p = self.request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("q"):
            qs = qs.filter(registration__registration_no__icontains=p["q"][:40])
        return qs.order_by("-created_at")

    @extend_schema(request=TagPlateOrderInput, responses={201: TagPlateOrderSerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        from apps.fleet import selectors as fleet_selectors
        from apps.fleet.models import Registration

        body = TagPlateOrderInput(data=request.data)
        body.is_valid(raise_exception=True)
        reg = (
            Registration.objects.filter(
                registration_no=body.validated_data["registration_no"].strip(),
                vehicle__in=fleet_selectors.scope_vehicles(request.user),
            )
            .select_related("vehicle")
            .first()
        )
        if reg is None:
            raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404)
        made = plates.create_order(actor=request.user, registration=reg)
        return Response(
            TagPlateOrderSerializer(self.get_queryset().get(pk=made.pk)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=TagPlateBindInput, responses={200: TagPlateOrderSerializer})
    @action(detail=True, methods=["post"], url_path="bind")
    def bind(self, request: Request, pk: Any = None) -> Response:
        body = TagPlateBindInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        plates.bind_arrived(
            actor=request.user,
            order=self.get_object(),
            qr=d["qr"],
            nfc_url=d["nfc_url"],
            uhf=_read_of(d["uhf"]),
            body=_read_of(d["body"]) if d.get("body") else None,
        )
        return Response(TagPlateOrderSerializer(self.get_queryset().get(pk=pk)).data)

    @extend_schema(request=TagPlateFitInput, responses={200: TagPlateCheckSerializer})
    @action(detail=True, methods=["post"], url_path="fit")
    def fit(self, request: Request, pk: Any = None) -> Response:
        body = TagPlateFitInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        result = plates.fit(
            actor=request.user,
            order=self.get_object(),
            qr=d["qr"],
            nfc_url=d["nfc_url"],
            chassis_url=d["chassis_url"],
            photo_id=d["photo"],
        )
        return Response(result)

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["get"], url_path="pdf", pagination_class=None)
    def pdf(self, request: Request, pk: Any = None) -> Response:
        from apps.core import storage

        file = self.get_object().print_file
        if file is None:
            raise BusinessRuleError(
                "FILE_NOT_FOUND", "ফাইল পাওয়া যায়নি।", "File not found.", status=404
            )
        url, expires = storage.presign_get(file.object_key, file.original_name)
        return Response({"url": url, "expires_at": expires.isoformat()})


class PlateCheckView(APIView):
    """``POST /tags/plates/check/`` (``tags.verify``): QR only, QR and the plate's NFC, or with the
    chassis chip too. A registration outside the officer's scope looks like an unknown QR."""

    permission_classes = [HasPermission]
    permission_map = {"post": VERIFY}

    @extend_schema(request=TagPlateCheckInput, responses={200: TagPlateCheckSerializer})
    def post(self, request: Request) -> Response:
        from apps.fleet import selectors as fleet_selectors

        body = TagPlateCheckInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        reg = plates.registration_of_qr(d["qr"])
        qr = d["qr"]
        if reg is not None and not (
            fleet_selectors.scope_vehicles(request.user).filter(pk=reg.vehicle_id).exists()
        ):
            qr = ""  # out of scope: the same answer as an unknown code
        return Response(
            plates.check(
                actor=request.user, qr=qr, nfc_url=d["nfc_url"], chassis_url=d["chassis_url"]
            )
        )


class OldPlateView(APIView):
    """``GET /tags/plates/old/`` (``tags.plate_desk``): live registrations whose plate has no chip
    ("পুরোনো প্লেট"), oldest first; ``?due=1`` lists only those past ``SMART_PLATE_DEADLINE``."""

    permission_classes = [HasPermission]
    permission_map = {"get": PLATE_DESK}

    @extend_schema(responses={200: TagOldPlateSerializer(many=True)})
    def get(self, request: Request) -> Response:
        from apps.fleet import selectors as fleet_selectors

        qs = plates.old_plates(overdue_only=request.query_params.get("due") == "1").filter(
            vehicle__in=fleet_selectors.scope_vehicles(request.user)
        )
        due = plates.past_deadline()
        rows = [
            {
                "id": r.pk,
                "registration_no": r.registration_no,
                "plate_no_bn": r.plate_no_bn,
                "first_registered_on": r.first_registered_on,
                "valid_until": r.valid_until,
                "owner_name": r.owner_person.name_en or r.owner_person.name_bn,
                "zone": r.op_zone.code,
                "due": due,
            }
            for r in qs[:500]
        ]
        return Response(rows)


# ---------------------------------------------------------------- X13.4: readers and watch

MANAGE_READERS = "tags.manage_readers"
WATCH_PAGE = "page.watch"
WATCH_MANAGE = "watch.manage"


class ReadIngestView(APIView):
    """``POST /tags/reads/``: a reader sends what it saw. No user signs in: the request is signed
    with the reader's own credential (HMAC, a timestamp no older than ``READER_MAX_AGE_SECONDS``).
    The answer holds counts only, never a reason, so a reader learns nothing about a tag."""

    authentication_classes: list[Any] = []
    permission_classes: list[Any] = []
    parser_classes = [JSONParser]
    throttle_classes = [ReaderIPThrottle]

    @extend_schema(
        request=OpenApiTypes.OBJECT,
        responses={202: TagReadResultSerializer},
        description="Signed with X-Reader-Id, X-Reader-Timestamp and X-Reader-Signature.",
    )
    def post(self, request: Request) -> Response:
        body = request.body
        reader, adapter, signature = readers.authenticate(
            code=request.headers.get("X-Reader-Id", ""), headers=request.headers, body=body
        )
        readers.enforce_rate(reader)
        reads = readers.parse(adapter, body)
        result = readers.ingest(reader=reader, reads=reads, signature=signature)
        return Response(result, status=status.HTTP_202_ACCEPTED)


class ReaderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """The reader registry (``tags.manage_readers``): make a reader (its credential is shown once),
    rotate the credential, disable or enable it. A user sees the readers of their own
    organisation; the super administrator sees all."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": MANAGE_READERS,
        "retrieve": MANAGE_READERS,
        "create": MANAGE_READERS,
        "rotate": MANAGE_READERS,
        "disable": MANAGE_READERS,
        "enable": MANAGE_READERS,
    }
    serializer_class = TagReaderSerializer

    def get_queryset(self) -> Any:
        from apps.iam import selectors as iam_selectors

        if getattr(self, "swagger_fake_view", False):
            return Reader.objects.none()
        qs = Reader.objects.select_related("organisation", "police_division")
        user: Any = self.request.user
        if not iam_selectors.is_super_admin(user):
            qs = (
                qs.filter(organisation_id=user.organisation_id)
                if user.organisation_id
                else qs.none()
            )
        return qs

    @extend_schema(request=TagReaderInput, responses={201: TagReaderCredentialSerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        from apps.geo.models import Ward
        from apps.iam import selectors as iam_selectors
        from apps.iam.models import Organisation
        from apps.police.models import PoliceDivision

        data = TagReaderInput(data=request.data)
        data.is_valid(raise_exception=True)
        d = data.validated_data

        def pick(model: Any, key: str) -> Any:
            if not d.get(key):
                return None
            found = model.objects.filter(pk=d[key]).first()
            if found is None:
                raise BusinessRuleError("NOT_FOUND", "পাওয়া যায়নি।", "Not found.", status=404)
            return found

        own = getattr(request.user, "organisation", None)
        organisation = pick(Organisation, "organisation") or own
        if organisation is None:
            raise BusinessRuleError.from_code("READER_ORG_INVALID")
        if not iam_selectors.is_super_admin(request.user) and organisation.pk != getattr(
            own, "pk", None
        ):  # an administrator registers readers of their own organisation only (audit X13)
            raise BusinessRuleError.from_code("READER_ORG_OTHER")
        reader, credential = readers.create_reader(
            actor=request.user,
            code=d["code"],
            name=d["name"],
            kind=d["kind"],
            organisation=organisation,
            police_division=pick(PoliceDivision, "police_division"),
            ward=pick(Ward, "ward"),
            latitude=d.get("latitude"),
            longitude=d.get("longitude"),
            note=d.get("note", ""),
        )
        return self._with_credential(reader, credential, status.HTTP_201_CREATED)

    def _with_credential(self, reader: Reader, credential: str, code: int) -> Response:
        reader = self.get_queryset().get(pk=reader.pk)
        response = Response(
            {"reader": TagReaderSerializer(reader).data, "credential": credential}, status=code
        )
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(request=None, responses={200: TagReaderCredentialSerializer})
    @action(detail=True, methods=["post"], url_path="rotate")
    def rotate(self, request: Request, pk: Any = None) -> Response:
        reader, credential = readers.rotate_credential(actor=request.user, reader=self.get_object())
        return self._with_credential(reader, credential, status.HTTP_200_OK)

    @extend_schema(request=None, responses={200: TagReaderSerializer})
    @action(detail=True, methods=["post"], url_path="disable")
    def disable(self, request: Request, pk: Any = None) -> Response:
        done = readers.set_status(actor=request.user, reader=self.get_object(), status="DISABLED")
        return Response(TagReaderSerializer(self.get_queryset().get(pk=done.pk)).data)

    @extend_schema(request=None, responses={200: TagReaderSerializer})
    @action(detail=True, methods=["post"], url_path="enable")
    def enable(self, request: Request, pk: Any = None) -> Response:
        done = readers.set_status(actor=request.user, reader=self.get_object(), status="ACTIVE")
        return Response(TagReaderSerializer(self.get_queryset().get(pk=done.pk)).data)


class WatchEventViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """The police watch list (``page.watch``), inside the user's own area. Acknowledging,
    dismissing and opening a case need ``watch.manage``; nothing but a person closes an event."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": WATCH_PAGE,
        "retrieve": WATCH_PAGE,
        "acknowledge": WATCH_MANAGE,
        "dismiss": WATCH_MANAGE,
        "open_case": WATCH_MANAGE,
    }
    serializer_class = TagWatchEventSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return WatchEvent.objects.none()
        qs = watch.scoped_events(self.request.user).select_related("acted_by")
        p = self.request.query_params
        if p.get("status") == "open":
            qs = qs.filter(status__in=OPEN_WATCH_STATUSES)
        elif p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("rule"):
            qs = qs.filter(rule=p["rule"])
        if p.get("q"):
            q = p["q"][:40]
            qs = qs.filter(
                Q(registration__registration_no__icontains=q)
                | Q(uid__icontains=q)
                | Q(tag__uid__icontains=q)
            )
        return qs.order_by("-last_seen_at")

    @extend_schema(request=TagWatchNoteInput, responses={200: TagWatchEventSerializer})
    @action(detail=True, methods=["post"], url_path="acknowledge")
    def acknowledge(self, request: Request, pk: Any = None) -> Response:
        note = TagWatchNoteInput(data=request.data)
        note.is_valid(raise_exception=True)
        done = watch.acknowledge(
            actor=request.user, event=self.get_object(), note=note.validated_data["note"]
        )
        return Response(TagWatchEventSerializer(self.get_queryset().get(pk=done.pk)).data)

    @extend_schema(request=TagWatchNoteInput, responses={200: TagWatchEventSerializer})
    @action(detail=True, methods=["post"], url_path="dismiss")
    def dismiss(self, request: Request, pk: Any = None) -> Response:
        note = TagWatchNoteInput(data=request.data)
        note.is_valid(raise_exception=True)
        done = watch.dismiss(
            actor=request.user, event=self.get_object(), note=note.validated_data["note"]
        )
        return Response(TagWatchEventSerializer(self.get_queryset().get(pk=done.pk)).data)

    @extend_schema(request=TagWatchNoteInput, responses={200: TagWatchCaseSerializer})
    @action(detail=True, methods=["post"], url_path="open-case")
    def open_case(self, request: Request, pk: Any = None) -> Response:
        note = TagWatchNoteInput(data=request.data)
        note.is_valid(raise_exception=True)
        return Response(
            watch.open_case(
                actor=request.user, event=self.get_object(), note=note.validated_data["note"]
            )
        )
