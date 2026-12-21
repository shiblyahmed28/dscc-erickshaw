"""X18 §4.5: the OpenAPI schema is generated without errors and documents every API route."""

import re

import pytest
from drf_spectacular.generators import SchemaGenerator

from apps.core.tests.test_x18_api_fuzz import _table

pytestmark = pytest.mark.django_db


def _norm(path: str) -> str:
    """Path parameters (``{id}`` in the schema; a filled-in id, ``x18`` or a number in the URL
    table) all become ``*``."""
    path = re.sub(r"\{[^}]+\}", "*", path)
    path = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "*", path)
    return re.sub(r"/(x18|\d+)(?=/|$)", "/*", path)


def test_every_route_and_method_is_in_the_schema():
    schema = SchemaGenerator().get_schema(request=None, public=True)
    documented = {
        (_norm(path), method)
        for path, ops in schema["paths"].items()
        for method in ops
        if method in {"get", "post", "put", "patch", "delete"}
    }
    missing = [
        f"{method.upper()} {path}"
        for path, method in _table()
        if (_norm(path), method) not in documented
    ]
    assert not missing, f"{len(missing)} routes missing from the schema:\n" + "\n".join(
        missing[:40]
    )
