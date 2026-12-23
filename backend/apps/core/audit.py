"""Audit trail: ``audit.record(...)`` writes one append-only row per change (AGENTS.md §4, ADR-014).

Request context (client IP, user agent, request id) comes from a contextvar filled by
``AuditContextMiddleware``; the actor is always passed in explicitly by the service.
"""

import contextvars
import datetime
import decimal
import ipaddress
import logging
import uuid
from collections.abc import Callable, Iterable
from typing import Any

from django.conf import settings
from django.db import models, transaction
from django.http import HttpRequest, HttpResponse

from . import pii
from .enums import ActorType, AuditAction
from .middleware import get_request_id
from .models import AuditLog

logger = logging.getLogger(__name__)

_context: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "audit_context", default=None
)


def client_ip(meta: dict[str, Any]) -> str | None:
    """Client address: with N trusted proxies it is the Nth entry from the right of X-Forwarded-For
    (anything to its left is client-controlled and untrusted); otherwise ``REMOTE_ADDR``."""
    candidate = meta.get("REMOTE_ADDR")
    forwarded = meta.get("HTTP_X_FORWARDED_FOR", "")
    hops = [h.strip() for h in forwarded.split(",") if h.strip()]
    n = settings.TRUSTED_PROXY_COUNT
    if n > 0 and len(hops) >= n:
        candidate = hops[-n]
    try:
        return str(ipaddress.ip_address(candidate)) if candidate else None
    except ValueError:
        return None


def context_from_request(request: Any) -> dict[str, Any]:
    meta = request.META
    return {
        "ip": client_ip(meta),
        "user_agent": str(meta.get("HTTP_USER_AGENT", ""))[:500],
        "request_id": get_request_id() or str(getattr(request, "request_id", "")),
    }


class AuditContextMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        token = _context.set(context_from_request(request))
        try:
            return self.get_response(request)
        finally:
            _context.reset(token)


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, datetime.datetime | datetime.date | datetime.time):
        return value.isoformat()
    if isinstance(value, uuid.UUID | decimal.Decimal):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [_json_safe(v) for v in value]
    return str(value)


# Revision X (ADR-X01): the audit log shows NID, mobile, email and address in full and hides only
# secrets. This list does not depend on any setting, so a configuration change cannot unhide a
# secret (a test guards it). A key is secret when its lower-case name is listed or ends with one of
# the suffixes ("password_mode" is not a secret; "temporary_password" is).
SECRET_KEYS = frozenset(
    {
        "password",
        "secret",
        "token",
        "otp",
        "otp_code",
        "code_hash",
        "one_time_code",
        "pepper",
        "api_key",
        "private_key",
        "encryption_key",
        "signature",
        "authorization",
        "cookie",
        "credential",
        "credentials",
        "session_key",
        "email_host_password",
        "pii_encryption_key",
        "pii_hash_pepper",
        "national_nid_pepper",
        # the keyed NID digest: with the pepper it would allow offline matching, and it tells a
        # reader nothing the full NID (shown) does not
        "nid_hash",
    }
)
SECRET_SUFFIXES = ("_password", "_secret", "_token", "_pepper", "_api_key", "_private_key", "_otp")
# A plain NID is never stored, not even in the audit log (rule 2: encrypted at rest). ``record``
# turns a ``nid`` value or a ``nid_encrypted`` blob into ``nid_sealed`` (the encrypted blob, base64)
# and ``open_sealed`` turns it back into ``nid`` for the audit viewer.
NID_SEALED_KEY = "nid_sealed"


def is_secret_key(key: str) -> bool:
    name = str(key).lower()
    return name in SECRET_KEYS or name.endswith(SECRET_SUFFIXES)


def _protect(value: Any) -> Any:
    """Copy of ``value`` with secrets replaced by ``<redacted>`` and NIDs sealed (encrypted)."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            name = str(key).lower()
            if is_secret_key(name):
                out[str(key)] = pii.REDACTED
            elif name == "nid" and isinstance(item, str | int) and not isinstance(item, bool):
                if item != "":
                    out[NID_SEALED_KEY] = pii.seal_nid(str(item))
            elif (
                name.endswith("_nid")
                and isinstance(item, str | int)
                and pii.normalise_nid(str(item)).isdigit()
            ):
                out[f"{key}_sealed"] = pii.seal_nid(str(item))
            elif name == "nid_encrypted":
                if isinstance(item, bytes | bytearray | memoryview) and item:
                    out[NID_SEALED_KEY] = pii.seal(bytes(item))
                elif isinstance(item, str) and item:  # already sealed (the form_data shape)
                    out[NID_SEALED_KEY] = item
            else:
                out[str(key)] = _protect(item)
        return out
    if isinstance(value, list | tuple):
        return [_protect(v) for v in value]
    return value


def open_sealed(value: Any) -> Any:
    """For the audit viewer: every ``nid_sealed`` becomes ``nid`` with the full number."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if key == NID_SEALED_KEY and isinstance(item, str):
                try:
                    out["nid"] = pii.unseal(item)
                except ValueError:
                    out["nid"] = pii.REDACTED  # an unknown key: say so rather than fail
            elif key.endswith("_nid_sealed") and isinstance(item, str):
                try:
                    out[key.removesuffix("_sealed")] = pii.unseal(item)
                except ValueError:
                    out[key.removesuffix("_sealed")] = pii.REDACTED
            else:
                out[key] = open_sealed(item)
        return out
    if isinstance(value, list):
        return [open_sealed(v) for v in value]
    return value


def snapshot(instance: models.Model, fields: Iterable[str] | None = None) -> dict[str, Any]:
    """JSON-safe dict of a model instance (UUID / date / Decimal become strings; FKs become ids)."""
    wanted = set(fields) if fields is not None else None
    data: dict[str, Any] = {}
    for field in instance._meta.concrete_fields:
        if wanted is not None and field.name not in wanted and field.attname not in wanted:
            continue
        value = getattr(instance, field.attname)
        if field.attname == "nid_encrypted":  # kept encrypted, shown in full by ``open_sealed``
            if value:
                data[NID_SEALED_KEY] = pii.seal(bytes(value))
            continue
        data[field.attname] = _json_safe(value)
    return data


def _actor_type(actor: Any) -> str:
    if actor is None:
        return ActorType.SYSTEM
    return ActorType.CITIZEN if getattr(actor, "user_type", None) == "CITIZEN" else ActorType.USER


def record(
    *,
    actor: Any,
    action: str,
    entity: str,
    entity_id: Any,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    request: Any = None,
    actor_type: str | None = None,
) -> AuditLog | None:
    """Write one audit row. Secrets are redacted from ``before``/``after`` and a NID is stored
    encrypted (``nid_sealed``); everything else, personal data included, is kept as given.

    A failed write is logged at ERROR; with ``AUDIT_RAISE_ON_FAILURE`` (dev, tests) it is re-raised,
    otherwise the caller carries on (ADR-014). The write runs in a savepoint so a failure cannot
    poison the caller's transaction.
    """
    ctx = context_from_request(request) if request is not None else (_context.get() or {})
    try:
        with transaction.atomic():
            return AuditLog.objects.create(
                actor_user=actor if getattr(actor, "pk", None) else None,
                actor_type=actor_type or _actor_type(actor),
                action=AuditAction(action),
                entity=entity,
                entity_id=str(entity_id),
                before=_json_safe(_protect(before)) if before is not None else None,
                after=_json_safe(_protect(after)) if after is not None else None,
                ip=ctx.get("ip"),
                user_agent=ctx.get("user_agent", ""),
                request_id=ctx.get("request_id", ""),
            )
    except Exception:
        logger.exception("audit write failed: %s %s#%s", action, entity, entity_id)
        if settings.AUDIT_RAISE_ON_FAILURE:
            raise
        return None
