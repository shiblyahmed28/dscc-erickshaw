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


def snapshot(instance: models.Model, fields: Iterable[str] | None = None) -> dict[str, Any]:
    """JSON-safe dict of a model instance (UUID / date / Decimal become strings; FKs become ids)."""
    wanted = set(fields) if fields is not None else None
    data: dict[str, Any] = {}
    for field in instance._meta.concrete_fields:
        if wanted is not None and field.name not in wanted and field.attname not in wanted:
            continue
        data[field.attname] = _json_safe(getattr(instance, field.attname))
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
    """Write one audit row. Personal data is redacted from ``before``/``after``.

    A failed write is logged at ERROR; with ``AUDIT_RAISE_ON_FAILURE`` (dev, tests) it is re-raised,
    otherwise the caller carries on (ADR-014). The write runs in a savepoint so a failure cannot
    poison the caller's transaction.
    """
    ctx = context_from_request(request) if request is not None else (_context.get() or {})
    keys = settings.AUDIT_REDACT_FIELDS
    try:
        with transaction.atomic():
            return AuditLog.objects.create(
                actor_user=actor if getattr(actor, "pk", None) else None,
                actor_type=actor_type or _actor_type(actor),
                action=AuditAction(action),
                entity=entity,
                entity_id=str(entity_id),
                before=pii.redact(_json_safe(before), keys) if before is not None else None,
                after=pii.redact(_json_safe(after), keys) if after is not None else None,
                ip=ctx.get("ip"),
                user_agent=ctx.get("user_agent", ""),
                request_id=ctx.get("request_id", ""),
            )
    except Exception:
        logger.exception("audit write failed: %s %s#%s", action, entity, entity_id)
        if settings.AUDIT_RAISE_ON_FAILURE:
            raise
        return None
