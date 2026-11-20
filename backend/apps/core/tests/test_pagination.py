from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apps.core.pagination import StandardPagination


def _size(query: str) -> int:
    request = Request(APIRequestFactory().get(f"/x/?{query}"))
    size = StandardPagination().get_page_size(request)
    assert size is not None
    return size


def test_default_is_25():
    assert _size("") == 25


def test_capped_at_100():
    assert _size("page_size=500") == 100
    assert _size("page_size=50") == 50
