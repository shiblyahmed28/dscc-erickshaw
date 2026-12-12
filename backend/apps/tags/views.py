"""API of the tag registry (X13.1): ``/api/v1/tags/``.

Batches, tags and events for administrators (``tags.view``, ``tags.manage_batches``, ``tags.block``)
and the check of a tap or a read (``tags.verify``). The registry is not zone data: a tag has no zone
until X13.2 and X13.3 bind it to a chassis or a plate, and those endpoints scope by zone. Every
write
is in ``services`` and audited.
"""

from typing import Any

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

from . import keys, selectors, services, supplier, verification
from .enums import TagKind
from .models import Tag, TagBatch
from .serializers import (
    TagBatchInput,
    TagBatchSerializer,
    TagCheckSerializer,
    TagEventSerializer,
    TagManifestInput,
    TagOptionsSerializer,
    TagReasonInput,
    TagRecordSerializer,
    TagVerifyNfcInput,
    TagVerifyUhfInput,
)

VIEW = "tags.view"
MANAGE = "tags.manage_batches"
BLOCK = "tags.block"
VERIFY = "tags.verify"
MAX_MANIFEST_BYTES = 8 * 1024 * 1024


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
