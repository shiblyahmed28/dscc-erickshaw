"""Reference sections of the documents, generated from the code (X1.5), so they cannot drift.

``render(section)`` returns the Markdown of one section; ``splice`` puts it between the document's
markers ``<!-- BEGIN GENERATED: name -->`` and ``<!-- END GENERATED: name -->``. ``make docs-gen``
rewrites them; ``make check-docs`` (part of ``make ci``) fails when one is out of date. The output
depends only on the code: no database rows, no dates.
"""

import importlib
import re
from collections.abc import Iterator
from typing import Any

from django.apps import apps
from django.db import models
from django.urls import URLPattern, URLResolver, get_resolver

from .registry import DEFAULT_ROLES, PERMISSIONS

# which section goes into which document (paths from the repository root)
DOCUMENTS: dict[str, str] = {
    "rbac": "docs/RBAC.md",
    "rbac_endpoints": "docs/RBAC.md",  # X10.1: permission -> the API operations that need it
    "role_matrix": "docs/RBAC.md",  # X10.1: the tested role matrix (apps/iam/role_matrix.py)
    "api": "docs/API.md",
    "database": "DATABASE.md",
}
_METHODS = ("get", "post", "put", "patch", "delete")
# checks a view makes itself beyond its permission map; a test fails if a route here is gone
EXTRA_CHECKS: dict[tuple[str, str], str] = {
    ("/api/v1/finance/payments/{pk}/verify/", "POST"): (
        "both are needed: `payment.record_counter` and `reconciliation.manage`"
    ),
    ("/api/v1/fleet/chassis/settings/", "PATCH"): "also `chassis.manage`",
    ("/api/v1/fleet/registrations/{pk}/requests/", "POST"): (
        "also the permission of the request type (`registration.transfer`, …)"
    ),
    ("/api/v1/fleet/registrations/{pk}/fitness-renewal/", "POST"): (
        "also `application.create_counter`"
    ),
    ("/api/v1/core/settings/", "GET"): "only the settings whose own permission the user holds",
    ("/api/v1/core/settings/{key}/history/", "GET"): "also the setting's own permission",
    ("/api/v1/core/settings/{key}/versions/", "POST"): "also the setting's own permission",
}


def markers(section: str) -> tuple[str, str]:
    return f"<!-- BEGIN GENERATED: {section} -->", f"<!-- END GENERATED: {section} -->"


def splice(document: str, section: str, body: str) -> str:
    """``document`` with ``body`` between the markers of ``section``. Raises ``ValueError`` when
    a marker is missing, doubled or in the wrong order (never silently appends)."""
    begin, end = markers(section)
    if document.count(begin) != 1 or document.count(end) != 1:
        raise ValueError(f"expected exactly one {begin} and one {end}")
    head, rest = document.split(begin)
    if end not in rest:
        raise ValueError(f"{end} comes before {begin}")
    tail = rest.split(end)[1]
    return f"{head}{begin}\n\n{body.rstrip()}\n\n{end}{tail}"


def _cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _table(header: tuple[str, ...], rows: list[tuple[Any, ...]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


# ---------------------------------------------------------------------------- RBAC


def render_rbac() -> str:
    roles = sorted(DEFAULT_ROLES, key=lambda r: (r.kind, -r.rank, r.code))
    role_rows = [(f"`{r.code}`", r.name_en, r.kind, r.rank, len(r.permissions)) for r in roles]
    perm_rows = []
    for p in sorted(PERMISSIONS, key=lambda p: (p.module, p.code)):
        holders = sorted(
            r.code for r in roles if p.code in r.permissions and r.code != "super_admin"
        )
        perm_rows.append(
            (
                f"`{p.code}`",
                p.module,
                p.kind,
                p.name_en,
                ", ".join(holders) if holders else "(super_admin only)",
            )
        )
    return "\n".join(
        [
            f"### Default roles ({len(roles)})",
            "",
            _table(("Role", "Name", "Organisation", "Rank", "Permissions"), role_rows),
            "",
            f"### Permissions ({len(perm_rows)}) and the default roles that hold them",
            "",
            "`super_admin` holds every permission and is not repeated.",
            "",
            _table(("Code", "Module", "Kind", "Name", "Default roles"), perm_rows),
        ]
    )


# ---------------------------------------------------------------------------- API


def _walk(patterns: list[Any], prefix: str = "") -> Iterator[tuple[str, URLPattern]]:
    for p in patterns:
        part = prefix + str(p.pattern)
        if isinstance(p, URLResolver):
            yield from _walk(p.url_patterns, part)
        else:
            yield part, p


def clean_path(raw: str) -> str:
    """A URL pattern as readers write it: ``/api/v1/things/{pk}/``."""
    path = re.sub(r"\(\?P<(\w+)>[^)]*\)", r"{\1}", raw)
    path = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", path)
    return "/" + path.replace("^", "").replace("$", "").replace("\\.", ".")


def _codes(value: Any) -> str:
    items = value if isinstance(value, list | tuple) else (value,)
    return " or ".join(f"`{v}`" for v in items)


def _refused(cls: Any, key: str, method: str, initkwargs: dict[str, Any]) -> bool:
    """Routed but nobody may call it: ``HasPermission`` with no permission declared for it."""
    classes = initkwargs.get("permission_classes", getattr(cls, "permission_classes", []))
    if "HasPermission" not in [getattr(c, "__name__", "") for c in classes]:
        return False
    if any("get_permissions" in vars(k) for k in cls.__mro__ if k.__module__.startswith("apps.")):
        return False
    mapping = getattr(cls, "permission_map", None) or {}
    return not (key in mapping or method in mapping or getattr(cls, "required_permission", None))


def _access(cls: Any, key: str, method: str, initkwargs: dict[str, Any]) -> str:
    classes = initkwargs.get("permission_classes", getattr(cls, "permission_classes", []))
    names = [getattr(c, "__name__", str(c)) for c in classes]
    mapping = getattr(cls, "permission_map", None) or {}
    if "HasPermission" in names:
        for candidate in (key, method):
            if candidate in mapping:
                return _codes(mapping[candidate])
        required = getattr(cls, "required_permission", None)
        return _codes(required) if required else "checked in the view"
    if not names or "AllowAny" in names:
        return "public"
    return ", ".join(sorted(names))


def endpoints() -> list[tuple[str, str, str]]:
    """``(path, METHOD, access)`` of every API route."""
    found: set[tuple[str, str, str]] = set()
    for raw, pattern in _walk(get_resolver().url_patterns):
        path = clean_path(raw)
        if not path.startswith("/api/") or "{format}" in path or ".*" in path:
            continue  # ".*" is the 404 catch-all
        callback: Any = pattern.callback
        cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
        if cls is None:
            found.add((path, "ANY", "function view"))
            continue
        initkwargs = getattr(callback, "initkwargs", {}) or {}
        actions = getattr(callback, "actions", None)
        if actions:
            pairs = [(m, a) for m, a in actions.items() if m in _METHODS]
        else:
            pairs = [(m, m) for m in _METHODS if hasattr(cls, m)]
        allowed = getattr(cls, "http_method_names", _METHODS)
        for method, key in pairs:
            if method not in allowed or _refused(cls, key, method, initkwargs):
                continue
            access = _access(cls, key, method, initkwargs)
            extra = EXTRA_CHECKS.get((path, method.upper()))
            if extra:
                access = f"{access}; {extra}"
            found.add((path, method.upper(), access))
    order = {m.upper(): i for i, m in enumerate(_METHODS)}
    return sorted(found, key=lambda e: (e[0], order.get(e[1], 9)))


def render_api() -> str:
    rows = endpoints()
    groups: dict[str, list[tuple[str, str, str]]] = {}
    for path, method, access in rows:
        parts = path.strip("/").split("/")
        groups.setdefault(parts[2] if len(parts) > 2 else parts[-1], []).append(
            (path, method, access)
        )
    out = [
        f"{len(rows)} operations. **Access** is the permission a staff user needs (any one when "
        "several are named; the data is also scoped to the user's zone, division or "
        "organisation), or the permission class. Extra checks a view makes are named after a "
        "semicolon; every view may also check the record's state, the payee or ownership.",
    ]
    for name in sorted(groups):
        out += [
            "",
            f"### {name}",
            "",
            _table(
                ("Path", "Method", "Access"),
                [(f"`{p}`", m, a) for p, m, a in groups[name]],
            ),
        ]
    return "\n".join(out)


# ---------------------------------------------------------------------------- database


def _column(field: Any) -> str:
    if field.is_relation and field.related_model is not None:
        return f"{field.column} → {field.related_model._meta.db_table}"
    return str(field.column)


def project_models() -> list[type[models.Model]]:
    found = [
        m
        for m in apps.get_models()
        if m.__module__.startswith("apps.") and m._meta.managed and not m._meta.proxy
    ]
    return sorted(found, key=lambda m: m._meta.db_table)


def render_database() -> str:
    found = project_models()
    by_app: dict[str, list[type[models.Model]]] = {}
    for model in found:
        by_app.setdefault(model._meta.app_label, []).append(model)
    base = {"id", "created_at", "updated_at", "created_by_id", "updated_by_id"}
    out = [
        f"{len(found)} managed tables in {len(by_app)} apps (Django's own tables, link tables made "
        "by Django and database views are not listed). The shared columns "
        "`id, created_at, created_by_id, updated_at, updated_by_id` are left out of each row. "
        "**Constraints** are the named ones declared on the model (raw-SQL exclusion constraints "
        "are described in the hand-written sections).",
    ]
    for label in sorted(by_app):
        rows = []
        for model in by_app[label]:
            columns = [
                _column(f) for f in model._meta.local_concrete_fields if f.column not in base
            ]
            constraints = [c.name for c in model._meta.constraints]
            rows.append(
                (
                    f"`{model._meta.db_table}`",
                    model.__name__,
                    ", ".join(columns),
                    ", ".join(constraints) or "—",
                )
            )
        out += ["", f"### {label}", "", _table(("Table", "Model", "Columns", "Constraints"), rows)]
    return "\n".join(out)


def project_enums() -> list[tuple[str, str, list[str]]]:
    """``(app, class name, values)`` of every ``TextChoices`` in the apps' ``enums.py``."""
    found = []
    for config in apps.get_app_configs():
        if not config.name.startswith("apps."):
            continue
        try:
            module = importlib.import_module(f"{config.name}.enums")
        except ModuleNotFoundError:
            continue
        for name, value in vars(module).items():
            if (
                isinstance(value, type)
                and issubclass(value, models.TextChoices)
                and value.__module__ == module.__name__
            ):
                found.append((config.label, name, list(value.values)))
    return sorted(found)


def render_database_enums() -> str:
    rows = [(app, name, ", ".join(values)) for app, name, values in project_enums()]
    return "\n".join(
        [
            "### Status values and other choices (`apps/*/enums.py`)",
            "",
            _table(("App", "Choices", "Values"), rows),
        ]
    )


def render_rbac_endpoints() -> str:
    """X10.1: every permission with the API operations that accept it (any one of several codes
    named on an operation is enough). The other kinds of access (public, signed-in, citizen) are
    listed in the endpoint walk's allowlist (``iam/tests/test_x101_rbac.py``)."""
    by_code: dict[str, list[str]] = {}
    for path, method, access in endpoints():
        for code in re.findall(r"`([a-z_]+\.[a-z_.]+)`", access.split(";")[0]):
            by_code.setdefault(code, []).append(f"{method} `{path}`")
    rows = [(f"`{code}`", "<br>".join(ops)) for code, ops in sorted(by_code.items())]
    unused = sorted({p.code for p in PERMISSIONS} - set(by_code))
    return "\n".join(
        [
            f"{len(rows)} permissions guard API operations. The others guard pages, menu items, "
            "fields or checks inside a service (no operation names them directly): "
            + ", ".join(f"`{c}`" for c in unused)
            + ".",
            "",
            _table(("Permission", "API operations"), rows),
        ]
    )


def render_role_matrix() -> str:
    from .role_matrix import MATRIX

    def codes(items: tuple[str, ...]) -> str:
        return ", ".join(f"`{c}`" for c in items) or "—"

    return _table(
        ("Role", "Pages allowed", "Pages refused", "Actions allowed", "Actions refused"),
        [
            (
                f"`{r.role}`",
                codes(r.pages_allowed),
                codes(r.pages_refused),
                codes(r.actions_allowed),
                codes(r.actions_refused),
            )
            for r in MATRIX
        ],
    )


RENDERERS = {
    "rbac": render_rbac,
    "role_matrix": render_role_matrix,
    "rbac_endpoints": render_rbac_endpoints,
    "api": render_api,
    "database": render_database,
}


def render(section: str) -> str:
    if section == "database":
        return render_database() + "\n\n" + render_database_enums()
    return RENDERERS[section]()
