"""X18 §4.3 (W03): the RBAC matrix, generated from the URL table and the role grants.

Every API route that declares a permission is called with GET as every built-in role, as a citizen
and as nobody. A role that holds none of the route's codes must be refused (403, or a neutral 404);
one that holds a code must not be refused by the permission check; nobody gets a server error.
Set ``QA_MATRIX_DIR`` to write ``RBAC_MATRIX.md`` and ``rbac_matrix.csv`` there."""

import csv
import os
import re
import uuid
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from django.core.management import call_command
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.test import APIClient

from apps.core.permissions import HasPermission, permission_codes_for, user_has_permission
from apps.iam.models import Role
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db
UID = str(uuid.UUID(int=18))
# Routes where a role that holds the page code is still refused by a check inside the view (read
# in the code, X18-T2): a manufacturer portal needs a manufacturer profile (or an act-as header),
# the chassis review needs the stage's own code (chassis.verify or chassis.approve), a revenue
# report needs ``can_see_revenue``, the paper-forms report needs its own code. Anything else that
# refuses a role holding the code is a finding.
SECOND_CHECK = (
    "/api/v1/fleet/portal/",
    "/api/v1/manufacturing/portal/",
    "/api/v1/tags/portal/",
    "/api/v1/fleet/chassis-review/",
    "/api/v1/reports/fixed/revenue-by-payee/",
    "/api/v1/reports/forms-outside-system/",
)


def _fill(route: str) -> str | None:
    if "format" in route:
        return None
    route = re.sub(r"<uuid:\w+>", UID, route)
    route = re.sub(r"<int:\w+>", "1", route)
    route = re.sub(r"<\w+:\w+>", "x18", route)
    route = re.sub(r"\(\?P<\w+>[^)]*\)", "x18", route)
    route = route.replace("^", "").replace("$", "").replace("\\.", ".")
    return None if re.search(r"[()\[\]?*+\\]", route) else route


def _walk(patterns: Any, prefix: str = "") -> Any:
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from _walk(p.url_patterns, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefix + str(p.pattern), p.callback


def routes() -> list[dict[str, Any]]:
    """Every GET route under /api/v1/ with the codes it needs ([] when it declares none)."""
    out = []
    for raw, cb in _walk(get_resolver().url_patterns):
        path = _fill(raw)
        if path is None or not path.startswith("api/v1/"):
            continue
        cls = getattr(cb, "cls", None) or getattr(cb, "view_class", None)
        if cls is None:
            continue
        actions = getattr(cb, "actions", None)
        if actions is not None and "get" not in actions:
            continue
        if actions is None and not hasattr(cls, "get"):
            continue
        guarded = any(
            isinstance(c, type) and issubclass(c, HasPermission) for c in cls.permission_classes
        )
        codes: tuple[str, ...] = ()
        if guarded:
            view = cls(**getattr(cb, "initkwargs", {}))
            view.action = (actions or {}).get("get")
            codes = permission_codes_for(view, SimpleNamespace(method="GET"))
        extra = tuple(
            c.__name__
            for c in cls.permission_classes
            if isinstance(c, type) and not issubclass(c, HasPermission)
        )
        out.append({"path": "/" + path, "guarded": guarded, "codes": codes, "extra": extra})
    return out


def _status(client: APIClient, path: str) -> tuple[int, str]:
    client.raise_request_exception = False
    resp = client.get(path)
    code = ""
    if resp.status_code in (401, 403):
        try:
            body = resp.json()
            code = (
                str(body.get("code") or body.get("detail") or "")[:60]
                if isinstance(body, dict)
                else ""
            )
        except ValueError:
            code = ""
    return resp.status_code, code


def test_the_rbac_matrix(make_actor, django_user_model):  # noqa: F811
    call_command("seed_rules", verbosity=0)  # the fees, limits and windows a real server has
    call_command("seed_settings", verbosity=0)
    table = routes()
    assert len(table) > 300, "the URL walk found too few routes"
    users: dict[str, Any] = {
        r.code: make_actor(r.code) for r in Role.objects.filter(is_active=True)
    }
    citizen = django_user_model.objects.create_user(
        "x18.citizen@example.com", user_type="CITIZEN", keycloak_sub=f"sub-{uuid.uuid4()}"
    )
    who: dict[str, APIClient | None] = {}
    for name, user in {**users, "(citizen)": citizen}.items():
        c = APIClient()
        c.force_authenticate(user)
        who[name] = c
    who["(anonymous)"] = APIClient()

    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    for r in table:
        for name, client in who.items():
            assert client is not None
            actual, why = _status(client, r["path"])
            if name in users:
                holds = any(user_has_permission(users[name], c) for c in r["codes"])
            else:
                holds = False
            if r["guarded"]:
                expected = "allow" if holds else "deny"
                if expected == "deny":
                    verdict = "ok" if actual in (401, 403, 404) else "LEAK"
                else:
                    if actual not in (401, 403):
                        verdict = "ok"
                    else:  # a second guard (the portal's own organisation, city staff only, ...)
                        second = r["extra"] or r["path"].startswith(SECOND_CHECK)
                        verdict = "extra guard" if second else "REFUSED"
            else:
                expected, verdict = "own rules", "ok"
            if actual >= 500:
                verdict = "SERVER ERROR"
            rows.append(
                {"route": r["path"], "codes": "|".join(r["codes"]), "who": name,
                 "expected": expected, "actual": actual, "verdict": verdict, "why": why,
                 "guards": "|".join(r["extra"])}
            )  # fmt: skip
            if verdict not in ("ok", "extra guard"):
                problems.append(f"{verdict}: {name} GET {r['path']} -> {actual} ({r['codes']})")

    out = os.environ.get("QA_MATRIX_DIR")
    if out:
        _write(Path(out), table, users, rows)
    assert not problems, "\n".join(problems[:60]) + f"\n({len(problems)} in all)"


def _write(
    folder: Path, table: list[dict[str, Any]], users: dict[str, Any], rows: list[dict[str, Any]]
) -> None:
    with (folder / "rbac_matrix.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    by_who: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        by_who[row["who"]][row["verdict"]] += 1
    guarded = sum(1 for r in table if r["guarded"])
    lines = [
        "# RBAC matrix (generated by `test_x18_rbac_matrix.py`)",
        "",
        f"{len(table)} GET routes under `/api/v1/`, {guarded} of them behind a permission; "
        f"each was called as {len(users)} built-in roles, a citizen and nobody. "
        "The full result is `rbac_matrix.csv` "
        "(route, codes, who, expected, actual, verdict).",
        "",
        "| Who | ok | extra guard | LEAK | REFUSED | SERVER ERROR |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, v in sorted(by_who.items()):
        lines.append(
            f"| {name} | {v['ok']} | {v['extra guard']} | {v['LEAK']} | {v['REFUSED']} "
            f"| {v['SERVER ERROR']} |"
        )
    lines += [
        "",
        "extra guard: the role holds the code but a second check refuses it (a portal that "
        "needs a manufacturer profile, city staff only, a stage code). LEAK: a role without the "
        "permission was not refused. REFUSED: a role with the code was refused with no known "
        "second check. "
        "(403/401). Routes with no permission class (public, citizen or sign-in only) follow "
        "their own rules and are checked for server errors only. Only GET is generated; writes "
        "are covered by each stage's tests. Object-level and zone checks are in T3 to T5.",
    ]
    (folder / "RBAC_MATRIX.md").write_text("\n".join(lines) + "\n")
