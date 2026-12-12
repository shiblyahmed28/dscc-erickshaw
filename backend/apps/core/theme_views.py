"""The appearance editor's API and the stylesheet (X12.2, docs/API.md `core`).

Editing needs ``appearance.manage``, publishing ``appearance.publish``. ``appearance.css`` is
public: it holds colours and fonts only, nothing about anyone.
"""

import uuid
from typing import Any

from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import theme_selectors, theme_services, theme_tokens
from .models import AppearanceTheme
from .permissions import HasPermission

MANAGE = "appearance.manage"
PUBLISH = "appearance.publish"


def _style(style: str) -> str:
    if style not in theme_tokens.STYLES:
        raise NotFound()
    return style


def theme_dict(row: AppearanceTheme | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": str(row.pk),
        "style": row.style,
        "status": row.status,
        "version": row.version,
        "tokens": theme_tokens.read_stored(row.style, row.tokens),
        "based_on_version": row.based_on_version,
        "published_at": row.published_at,
        "published_by": row.published_by.full_name_en if row.published_by else None,
        "updated_at": row.updated_at,
        "contrast": theme_tokens.contrast_report(
            row.style, theme_tokens.read_stored(row.style, row.tokens)
        ),
    }


class ThemesView(APIView):
    """``GET /core/appearance/themes/``: the editor's definitions and, per style, the built-in
    values, the published version and the caller's own draft."""

    permission_classes = [HasPermission]
    permission_map = {"get": MANAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        styles = {
            style: {
                "published": theme_dict(theme_selectors.published(style)),
                "draft": theme_dict(theme_selectors.draft_of(request.user, style)),
            }
            for style in theme_tokens.STYLES
        }
        return Response({**theme_tokens.metadata(), "styles": styles})


class DraftSerializer(s.Serializer[None]):
    tokens = s.DictField()
    based_on_version = s.IntegerField(required=False, allow_null=True, default=None, min_value=1)


class DraftView(APIView):
    """``PUT /core/appearance/themes/{style}/draft/``: keep the caller's draft."""

    permission_classes = [HasPermission]
    permission_map = {"put": MANAGE}

    @extend_schema(request=DraftSerializer, responses={200: dict})
    def put(self, request: Request, style: str) -> Response:
        body = DraftSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        row = theme_services.save_draft(
            actor=request.user,
            style=_style(style),
            tokens=body.validated_data["tokens"],
            based_on=body.validated_data["based_on_version"],
        )
        return Response(theme_dict(row))


class PublishView(APIView):
    """``POST /core/appearance/themes/{style}/publish/``: publish the caller's draft."""

    permission_classes = [HasPermission]
    permission_map = {"post": PUBLISH}

    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, style: str) -> Response:
        row = theme_services.publish(actor=request.user, style=_style(style))
        return Response(theme_dict(row))


class HistoryView(APIView):
    """``GET /core/appearance/themes/{style}/history/``: published and archived versions."""

    permission_classes = [HasPermission]
    permission_map = {"get": MANAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request, style: str) -> Response:
        rows = theme_selectors.history(_style(style))
        return Response({"versions": [theme_dict(r) for r in rows]})


class RestoreSerializer(s.Serializer[None]):
    version = s.IntegerField(min_value=1)


class RestoreView(APIView):
    """``POST .../themes/{style}/restore/``: an old version becomes the caller's draft."""

    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=RestoreSerializer, responses={200: dict})
    def post(self, request: Request, style: str) -> Response:
        body = RestoreSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        row = theme_services.restore(
            actor=request.user, style=_style(style), version=body.validated_data["version"]
        )
        return Response(theme_dict(row))


class AppearanceCssView(APIView):
    """``GET /api/v1/public/appearance.css``: the published looks as CSS, revalidated with an ETag
    (no stale copy after a publish). ``?draft=<id>`` gives that draft, to its author only."""

    permission_classes = [AllowAny]

    @extend_schema(responses={200: str})
    def get(self, request: Request) -> HttpResponse:
        asked = request.query_params.get("draft")
        if asked:
            if not request.user.is_authenticated:
                raise NotFound()
            try:
                draft_id = uuid.UUID(asked)
            except ValueError:
                raise NotFound() from None
            row = AppearanceTheme.objects.filter(
                pk=draft_id,
                status=AppearanceTheme.Status.DRAFT,
                created_by_id=request.user.pk,
            ).first()
            if row is None:
                raise NotFound()
            response = HttpResponse(theme_selectors.draft_css(row))
            response["Cache-Control"] = "private, no-store"
        else:
            css, etag = theme_selectors.css_bundle()
            if request.headers.get("If-None-Match") == etag:
                response = HttpResponse(status=304)
            else:
                response = HttpResponse(css)
            response["ETag"] = etag
            response["Cache-Control"] = "public, no-cache"
        response["Content-Type"] = "text/css; charset=utf-8"
        response["X-Content-Type-Options"] = "nosniff"
        return response
