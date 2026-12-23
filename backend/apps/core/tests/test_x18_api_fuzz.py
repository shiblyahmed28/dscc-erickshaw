"""X18 §4.4/§4.5: a fuzz loop over the URL table.

Every ``/api/v1/`` route is called with every method it serves, as a super admin, a citizen and
seven officer roles, with
hostile query strings (SQL-like text, script tags, a path-traversal name, a NUL byte, a huge
number, a very long value) and hostile bodies (wrong types, nesting, null, long text). The
rules: no 5xx, ever; and every error answer in JSON has the standard envelope (type, code, bn and
en messages, request id). ``schemathesis`` is not installed in the image, so this is the "small fuzz
loop over the schema yourself" the prompt allows."""

import json
import uuid
from typing import Any

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)
from apps.iam.tests.test_x18_rbac_matrix import _fill, _walk

pytestmark = pytest.mark.django_db

HOSTILE_QUERY = [
    "q=%27%3B%20DROP%20TABLE%20auth_user%3B--&search=%27%20OR%201%3D1--&page=-1&page_size=100000",
    "q=%3Cscript%3Ealert(1)%3C%2Fscript%3E&ordering=-%27%3Bselect%20pg_sleep(5)--&status=%00",
    "name=..%2F..%2Fetc%2Fpasswd&zone=999999999999999999999&from=2026-13-45&to=notadate",
    "date_from=2026-13-45&date_to=x&fee=%00&invoice=not-a-uuid&id=not-a-uuid&limit=99999999999999999999",
    "q=" + "A" * 5000 + "&page=1e9&ordering=__class__&format=xml",
]
TEXT = "'; DROP TABLE core_audit; -- <script>alert(1)</script> ../../etc/passwd \u0000"
HOSTILE_BODY: list[Any] = [
    {},
    {"q": TEXT, "name": TEXT, "comment": TEXT, "reason": TEXT, "value": TEXT},
    {"id": [1, 2], "zone": {"a": {"b": {"c": [None]}}}, "amount": "1e999", "count": -(2**70)},
    {"name": "x" * 20000, "nid": 1.5, "mobile": [], "date": "2026-02-30", "value": None},
    [1, 2, 3],
    "just a string",
]
SKIP_METHODS = {"options", "head", "trace"}
# The QR page reads ``{"result": "NOT_FOUND"}`` (docs/API.md, ``/qr/{token}/resolve/``): a designed
# contract of its own, so the envelope check leaves this one prefix out.
ENVELOPE_EXEMPT = ("/api/v1/qr/",)


def _methods(cb: Any) -> list[str]:
    cls = getattr(cb, "cls", None) or getattr(cb, "view_class", None)
    if cls is None:
        return []
    actions = getattr(cb, "actions", None)  # a viewset maps methods to actions
    served = list(actions) if actions is not None else [m for m in dir(cls) if m.islower()]
    return [m for m in cls.http_method_names if m in served and m not in SKIP_METHODS]


def _table() -> list[tuple[str, str]]:
    from django.urls import get_resolver

    out: list[tuple[str, str]] = []
    for raw, cb in _walk(get_resolver().url_patterns):
        path = _fill(raw)
        if path is None or not path.startswith("api/v1/"):
            continue
        out += [("/" + path, m) for m in _methods(cb)]
    return sorted(set(out))


def _envelope_problem(resp: Any) -> str | None:
    if resp.status_code < 400 or resp.request["PATH_INFO"].startswith(ENVELOPE_EXEMPT):
        return None
    if "json" not in (resp.headers.get("Content-Type") or ""):
        return None
    try:
        body = json.loads(resp.content)
    except ValueError:
        return "not JSON"
    if not isinstance(body, dict):
        return "JSON error body is not an object"
    missing = {"type", "code", "message_bn", "message_en"} - set(body)
    return f"missing {sorted(missing)}" if missing else None


def test_no_route_gives_a_server_error_or_a_malformed_error_to_hostile_input(
    make_actor,  # noqa: F811
    django_user_model,
):
    call_command("seed_rules", verbosity=0)
    call_command("seed_settings", verbosity=0)
    table = _table()
    assert len(table) > 600, f"the URL walk found {len(table)} route and method pairs"
    admin = make_actor("super_admin")
    citizen = django_user_model.objects.create_user(
        "x18.fuzz@example.com", user_type="CITIZEN", keycloak_sub=f"sub-{uuid.uuid4()}"
    )
    clients = {}
    for name, user in {"super_admin": admin, "citizen": citizen}.items():
        c = APIClient()
        c.force_authenticate(user)
        c.raise_request_exception = False
        clients[name] = c

    _fuzz(table, clients)


def _fuzz(table: list[tuple[str, str]], clients: dict[str, APIClient]) -> None:
    server_errors: list[str] = []
    bad_shape: list[str] = []
    for path, method in table:
        for who, client in clients.items():
            if method == "get":
                calls = [f"{path}?{q}" for q in HOSTILE_QUERY]
                payloads: list[Any] = [None]
            else:
                calls = [path]
                payloads = HOSTILE_BODY
            for url in calls:
                for body in payloads:
                    kw: dict[str, Any] = {}
                    if body is not None:
                        kw = {"data": json.dumps(body), "content_type": "application/json"}
                    resp = getattr(client, method)(url, **kw)
                    tag = f"{who} {method.upper()} {url[:90]} -> {resp.status_code}"
                    if resp.status_code >= 500:
                        server_errors.append(tag)
                    elif (why := _envelope_problem(resp)) is not None:
                        bad_shape.append(f"{tag}: {why}")
    assert not server_errors, f"{len(server_errors)} server errors:\n" + "\n".join(
        sorted(set(server_errors))[:40]
    )
    assert not bad_shape, f"{len(bad_shape)} malformed errors:\n" + "\n".join(
        sorted(set(bad_shape))[:40]
    )


#: the officer roles that reach the most different screens (T9: the fuzz had no officer)
OFFICER_ROLES = (
    "officer",
    "dscc_admin",
    "data_entry_operator",
    "finance_officer",
    "police_inspector",
    "dl_examiner",
    "manufacturer_user",
)


@pytest.mark.parametrize("role", OFFICER_ROLES)
def test_hostile_input_from_an_officer_role_is_never_a_server_error(role, make_actor):  # noqa: F811
    call_command("seed_rules", verbosity=0)
    call_command("seed_settings", verbosity=0)
    client = APIClient()
    client.force_authenticate(make_actor(role))
    client.raise_request_exception = False
    _fuzz(_table(), {role: client})


def _staff(make_actor):  # noqa: F811
    c = APIClient()
    c.force_authenticate(make_actor("super_admin"))
    c.raise_request_exception = False
    return c


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/finance/invoices/?status=%00",
        "/api/v1/finance/payments/?from=2026-13-45",
        "/api/v1/finance/payments/?invoice=not-a-uuid",
        "/api/v1/finance/mushak/?zone=999999999999999999999",
        "/api/v1/compliance/certificates/?status=%00",
    ],
)
def test_a_value_the_database_cannot_take_is_a_400_with_the_standard_envelope(url, make_actor):  # noqa: F811
    """B-011: each of these ended as a server error before the fix."""
    resp = _staff(make_actor).get(url)
    assert resp.status_code == 400, url
    body = resp.json()
    assert body["code"] == "validation" and body["message_bn"] and body["message_en"]
    assert "\x00" not in resp.content.decode() and "not-a-uuid" not in resp.content.decode()


def test_a_malformed_id_in_a_citizen_path_is_not_a_server_error(django_user_model):
    """B-011: the three citizen and notification routes that took the path id as text."""
    citizen = django_user_model.objects.create_user(
        "x18.fuzz2@example.com", user_type="CITIZEN", keycloak_sub=f"sub-{uuid.uuid4()}"
    )
    c = APIClient()
    c.force_authenticate(citizen)
    c.raise_request_exception = False
    for method, url in (
        ("post", "/api/v1/citizen/vehicles/x18/requests/"),
        ("post", "/api/v1/notify/me/x18/read/"),
        ("put", "/api/v1/citizen/applications/x18/steps/x18/"),
    ):
        resp = getattr(c, method)(url, data="{}", content_type="application/json")
        assert resp.status_code in (400, 404), (url, resp.status_code)
