"""The homepage's API (X10.8, ADR-X119, docs/API.md ``homepage``).

Public (no sign-in, read-only, no personal data): ``GET /public/homepage/``, the media files, and
``POST /public/application-status/``. Officer (``homepage.manage`` to edit, ``homepage.publish`` to
publish): ``/homepage/...``.
"""

import uuid
from typing import Any

from django.http import Http404, HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import links, storage
from apps.core.permissions import HasPermission

from . import selectors, serializers, services, status_check
from .models import HomeBlock, HomeMedia, HomeNotice, HomePage, HomeSite
from .throttles import HomepageReadThrottle, StatusCheckThrottle

MANAGE = "homepage.manage"
PUBLISH = "homepage.publish"


def _get(model: Any, pk: str) -> Any:
    try:
        return model.objects.get(pk=uuid.UUID(str(pk)))
    except ValueError, model.DoesNotExist:
        raise NotFound() from None


# ================================================================ public
def _body(request: Request) -> dict[str, Any]:
    """The JSON object of a write (anything else is an empty one, and the validator says why)."""
    data = request.data
    return data if isinstance(data, dict) else {}


class PublicHomepageView(APIView):
    """``GET /api/v1/public/homepage/?lang=bn``: the published pages, blocks, notices, FAQ and
    contact; fees come from the fee table. ``?preview=<token>`` (an administrator's signed link)
    shows the draft instead. Nothing is published yet: 404 (the shell then shows its own page)."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [HomepageReadThrottle]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        lang = request.query_params.get("lang", "bn")
        token = request.query_params.get("preview", "")
        if token and not services.check_preview(token):
            raise NotFound()
        payload = selectors.public_payload(lang if lang in selectors.LANGS else "bn", preview=token)
        if payload is None:
            raise NotFound()
        response = Response(payload)
        response["Cache-Control"] = "no-store" if token else "public, no-cache"
        return response


class PublicMediaView(APIView):
    """``GET /api/v1/public/homepage/media/<id>/``: a published image or PDF, with its own type."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [HomepageReadThrottle]

    @extend_schema(responses={200: bytes})
    def get(self, request: Request, media_id: str) -> HttpResponse:
        token = request.query_params.get("preview", "")
        preview = bool(token)
        if preview and not services.check_preview(token):
            raise Http404
        try:
            media = HomeMedia.objects.select_related("file").get(
                pk=uuid.UUID(str(media_id)), is_active=True
            )
        except ValueError, HomeMedia.DoesNotExist:
            raise Http404 from None
        if not selectors.media_servable(str(media.pk), preview=preview):
            raise Http404
        data = storage.read_object(media.file.object_key, max_bytes=media.file.size_bytes + 1)
        response = HttpResponse(data, content_type=media.file.mime_type)
        response["Cache-Control"] = "no-store" if preview else "public, max-age=3600"
        response["X-Content-Type-Options"] = "nosniff"
        if media.file.mime_type == "application/pdf":
            response["Content-Disposition"] = storage.content_disposition(
                media.title or "notice.pdf", inline=True
            )
        return response


class StatusSerializer(s.Serializer[None]):
    application_no = s.CharField(max_length=40)
    mobile = s.CharField(max_length=30)
    lang = s.ChoiceField(choices=["bn", "en"], default="bn")


class PublicStatusView(APIView):
    """``POST /api/v1/public/application-status/``: both numbers must match; every other case is
    one neutral ``{"found": false}`` (rule 19). Throttled per address."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [StatusCheckThrottle]

    @extend_schema(request=StatusSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        body = StatusSerializer(data=request.data)
        if not body.is_valid():
            return Response({"found": False})
        answer = status_check.lookup(**body.validated_data)
        return Response(answer or {"found": False})


# ================================================================ officer: overview
class OverviewView(APIView):
    """``GET /homepage/overview/``: pages with blocks, the site, notices, media, and whether the
    draft differs from the live version."""

    permission_classes = [HasPermission]
    permission_map = {"get": MANAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        latest = selectors.latest_version()
        return Response(
            {
                "pages": [
                    serializers.page_dict(p)
                    for p in HomePage.objects.prefetch_related("blocks").order_by("position")
                ],
                "site": serializers.site_dict(HomeSite.objects.first()),
                "notices": [serializers.notice_dict(n) for n in HomeNotice.objects.all()],
                "media": [
                    serializers.media_dict(m)
                    for m in HomeMedia.objects.select_related("file").filter(is_active=True)
                ],
                "live_version": latest.version if latest else None,
                "has_changes": selectors.has_unpublished_changes(),
                "options": selectors.editor_options(),
            }
        )


# ================================================================ officer: pages and blocks
class PageListView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}
    parser_classes = [JSONParser]

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request) -> Response:
        data = dict(request.data)
        page = services.create_page(
            actor=request.user, slug=data.pop("slug", ""), kind=data.pop("kind", "PAGE"), **data
        )
        return Response(serializers.page_dict(page), status=201)


class PageReorderView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=dict, responses={200: dict})
    def post(self, request: Request) -> Response:
        services.reorder_pages(actor=request.user, ids=list(_body(request).get("ids", [])))
        return Response({"ok": True})


class PageDetailView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"patch": MANAGE, "delete": MANAGE}

    @extend_schema(request=dict, responses={200: dict})
    def patch(self, request: Request, page_id: str) -> Response:
        page = services.update_page(
            actor=request.user, page=_get(HomePage, page_id), **dict(request.data)
        )
        return Response(serializers.page_dict(page))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, page_id: str) -> Response:
        services.delete_page(actor=request.user, page=_get(HomePage, page_id))
        return Response(status=204)


class BlockListView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request, page_id: str) -> Response:
        block = services.add_block(
            actor=request.user,
            page=_get(HomePage, page_id),
            block_type=str(_body(request).get("type", "")),
            data=_body(request).get("data", {}),
        )
        return Response(serializers.block_dict(block), status=201)


class BlockReorderView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=dict, responses={200: dict})
    def post(self, request: Request, page_id: str) -> Response:
        services.reorder_blocks(
            actor=request.user,
            page=_get(HomePage, page_id),
            ids=list(_body(request).get("ids", [])),
        )
        return Response({"ok": True})


class BlockDetailView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"patch": MANAGE, "delete": MANAGE}

    @extend_schema(request=dict, responses={200: dict})
    def patch(self, request: Request, block_id: str) -> Response:
        block = services.update_block(
            actor=request.user,
            block=_get(HomeBlock, block_id),
            data=_body(request).get("data"),
            is_visible=_body(request).get("is_visible"),
        )
        return Response(serializers.block_dict(block))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, block_id: str) -> Response:
        services.delete_block(actor=request.user, block=_get(HomeBlock, block_id))
        return Response(status=204)


# ================================================================ officer: media, site, notices
class MediaListView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request) -> Response:
        upload = request.FILES.get("file")
        if upload is None:
            from apps.core.exceptions import BusinessRuleError

            raise BusinessRuleError.from_code("FILE_EMPTY")
        media = services.upload_media(
            actor=request.user,
            uploaded_file=upload,
            alt_bn=str(_body(request).get("alt_bn", "")),
            alt_en=str(_body(request).get("alt_en", "")),
            title=str(_body(request).get("title", "")),
        )
        return Response(serializers.media_dict(media), status=201)


class MediaDetailView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"patch": MANAGE, "delete": MANAGE}

    @extend_schema(request=dict, responses={200: dict})
    def patch(self, request: Request, media_id: str) -> Response:
        media = services.update_media(
            actor=request.user,
            media=_get(HomeMedia, media_id),
            **dict(request.data),
        )
        return Response(serializers.media_dict(media))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, media_id: str) -> Response:
        services.remove_media(actor=request.user, media=_get(HomeMedia, media_id))
        return Response(status=204)


class SiteView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"put": MANAGE}

    @extend_schema(request=dict, responses={200: dict})
    def put(self, request: Request) -> Response:
        site = services.set_site(
            actor=request.user,
            logo_id=_body(request).get("logo_id"),
            hero_id=_body(request).get("hero_id"),
        )
        return Response(serializers.site_dict(site))


class NoticeListView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request) -> Response:
        notice = services.create_notice(actor=request.user, **dict(request.data))
        return Response(serializers.notice_dict(notice), status=201)


class NoticeDetailView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"patch": MANAGE, "delete": MANAGE}

    @extend_schema(request=dict, responses={200: dict})
    def patch(self, request: Request, notice_id: str) -> Response:
        notice = services.update_notice(
            actor=request.user, notice=_get(HomeNotice, notice_id), **dict(request.data)
        )
        return Response(serializers.notice_dict(notice))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, notice_id: str) -> Response:
        services.delete_notice(actor=request.user, notice=_get(HomeNotice, notice_id))
        return Response(status=204)


# ================================================================ officer: versions and preview
class VersionListView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": MANAGE, "post": PUBLISH}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response({"versions": [serializers.version_dict(v) for v in selectors.versions()]})

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request) -> Response:
        """Publish the draft."""
        row = services.publish(actor=request.user, note=str(_body(request).get("note", "")))
        return Response(serializers.version_dict(row), status=201)


class RestoreView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": PUBLISH}

    @extend_schema(request=dict, responses={200: dict})
    def post(self, request: Request) -> Response:
        try:
            version = int(_body(request).get("version", 0))
        except TypeError, ValueError:
            version = 0
        count = services.restore(actor=request.user, version=version)
        return Response({"pages": count})


class PreviewView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request) -> Response:
        token = services.preview_token(actor=request.user)
        url = f"{links.citizen_base()}/?preview={token}#/"
        return Response({"token": token, "url": url})
