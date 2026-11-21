"""``/api/v1/search/``: ``GET ?q=`` for text, ``POST {"q": …}`` for a full NID (never in a URL)."""

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission

from . import search


class SearchBody(serializers.Serializer[None]):
    q = serializers.CharField(max_length=60, trim_whitespace=True)


class SearchView(APIView):
    permission_classes = [HasPermission]
    permission_map = {
        "get": ("page.owners", "page.drivers", "page.vehicles", "page.applications"),
        "post": ("page.owners", "page.drivers"),
    }

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        term = str(request.query_params.get("q", "")).strip()[:60]
        if search.looks_like_nid(term):
            raise BusinessRuleError.from_code("SEARCH_NID_USE_POST")
        return Response(search.search(request.user, term))

    @extend_schema(request=SearchBody, responses={200: dict})
    def post(self, request: Request) -> Response:
        ser = SearchBody(data=request.data)
        ser.is_valid(raise_exception=True)
        term = ser.validated_data["q"]
        if search.looks_like_nid(term):
            return Response(search.search(request.user, term, by_nid=True))
        return Response(search.search(request.user, term))
