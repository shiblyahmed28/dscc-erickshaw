"""Domain events (ARCHITECTURE.md §5b): ``emit`` logs an event and, once the surrounding
transaction commits, runs its subscribers.

* ``emit`` writes ``core_event_log`` inside the caller's transaction and queues the dispatch with
  ``transaction.on_commit``: a rolled-back change emits nothing.
* Subscribers register with ``@subscriber("application.approved")`` (usually in an app's
  ``ready()``). A synchronous subscriber runs in-process and must be fast; an error in it is
  logged and never reaches the request. ``asynchronous=True`` runs it in a Celery task that gets the
  logged event by id.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from celery import shared_task
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction

from .models import EventLog

logger = logging.getLogger(__name__)

Handler = Callable[..., None]


@dataclass(frozen=True)
class _Subscriber:
    key: str
    fn: Handler
    asynchronous: bool


_subscribers: dict[str, list[_Subscriber]] = {}


def _key(fn: Handler) -> str:
    return f"{fn.__module__}.{fn.__qualname__}"


def subscriber(code: str, *, asynchronous: bool = False) -> Callable[[Handler], Handler]:
    """Register ``fn(*, code, payload, log_id)`` for events with this code."""

    def register(fn: Handler) -> Handler:
        bucket = _subscribers.setdefault(code, [])
        key = _key(fn)
        if all(s.key != key for s in bucket):  # ready() may run twice
            bucket.append(_Subscriber(key, fn, asynchronous))
        return fn

    return register


def subscribers_of(code: str) -> list[str]:
    return [s.key for s in _subscribers.get(code, [])]


def unregister(code: str, fn: Handler) -> None:
    """Remove a subscriber (tests)."""
    _subscribers[code] = [s for s in _subscribers.get(code, []) if s.key != _key(fn)]


def _plain(payload: dict[str, Any]) -> dict[str, Any]:
    """The payload as plain JSON (UUIDs, dates and Decimals become strings)."""
    data: dict[str, Any] = json.loads(json.dumps(payload, cls=DjangoJSONEncoder))
    return data


def emit(code: str, *, payload: dict[str, Any] | None = None, actor: Any = None) -> EventLog:
    """Log the event now (inside the caller's transaction) and dispatch it after commit."""
    row = EventLog.objects.create(
        code=code,
        payload=_plain(payload or {}),
        actor=actor if getattr(actor, "pk", None) else None,
    )
    transaction.on_commit(lambda: dispatch(row.pk))
    return row


def dispatch(log_id: int) -> None:
    """Run every subscriber of a logged event (called after commit)."""
    row = EventLog.objects.filter(pk=log_id).first()
    if row is None:  # pragma: no cover - committed rows do not vanish
        return
    for sub in list(_subscribers.get(row.code, [])):
        if sub.asynchronous:
            try:
                run_subscriber.delay(log_id, sub.key)
            except Exception:  # the broker being down must not break the request
                logger.exception("could not queue subscriber %s for %s", sub.key, row.code)
        else:
            _call(sub, row)


def _call(sub: _Subscriber, row: EventLog) -> None:
    try:
        sub.fn(code=row.code, payload=row.payload, log_id=row.pk)
    except Exception:
        logger.exception("subscriber %s failed for event %s #%s", sub.key, row.code, row.pk)


@shared_task(name="core.run_event_subscriber", bind=True, max_retries=3)
def run_subscriber(self: Any, log_id: int, key: str) -> None:
    """Celery wrapper for asynchronous subscribers: takes ids, looks the handler up by name."""
    row = EventLog.objects.filter(pk=log_id).first()
    if row is None:
        return
    sub = next((s for s in _subscribers.get(row.code, []) if s.key == key), None)
    if sub is None:
        logger.warning("subscriber %s is not registered any more (event %s)", key, log_id)
        return
    try:
        sub.fn(code=row.code, payload=row.payload, log_id=row.pk)
    except Exception as exc:
        logger.exception("subscriber %s failed for event %s #%s", key, row.code, row.pk)
        raise self.retry(exc=exc, countdown=2**self.request.retries) from exc
