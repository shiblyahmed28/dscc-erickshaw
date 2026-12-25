"""X10.7: is the real SMS gateway ready for a live test? Reads only, sends nothing.

The report never holds the API key or the secret: not the setting, not inside the URL (a query
string or a user part is dropped) and not inside an answer of the gateway.
"""

from __future__ import annotations

import socket
import ssl
from dataclasses import dataclass, field
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from apps.core import health
from integrations.sms.providers import cloudxino_url_fault

from . import sms
from .enums import SmsStatus
from .models import SmsMessage

#: the sweep runs every minute; older than this means beat or the worker is not running
SWEEP_FRESH = timedelta(seconds=150)
CONNECT_TIMEOUT = 5.0


@dataclass
class Report:
    lines: list[tuple[str, str]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    rows: list[str] = field(default_factory=list)

    def add(self, name: str, value: object) -> None:
        self.lines.append((name, str(value)))


def _setting(name: str) -> str:
    return str(getattr(settings, name, "") or "").strip()


def _redact(text: str) -> str:
    for name, mark in (("SMS_API_KEY", "[key]"), ("SMS_API_SECRET", "[secret]")):
        value = _setting(name)
        if value:
            text = text.replace(value, mark)
    return text


def _safe_url(url: str) -> str:
    parts = urlsplit(url)
    if not parts.hostname:
        return "(not a URL)" if url else "(empty)"
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{parts.hostname}{port}{parts.path}"


def reach(host: str, port: int) -> str:
    """DNS and the TLS handshake only; nothing is asked of the gateway. Empty text: reachable."""
    try:
        context = ssl.create_default_context()
        with (
            socket.create_connection((host, port), timeout=CONNECT_TIMEOUT) as raw,
            context.wrap_socket(raw, server_hostname=host),
        ):
            return ""
    except OSError as exc:  # DNS, refused, time-out and certificate errors are all OSError
        return type(exc).__name__


def _configuration(report: Report) -> None:
    provider = _setting("SMS_PROVIDER") or "mock"
    url, sender_id = _setting("SMS_API_URL"), _setting("SMS_SENDER_ID")
    secrets = {name: _setting(name) for name in ("SMS_API_KEY", "SMS_API_SECRET")}
    enabled = sms.enabled()
    report.add("SMS_PROVIDER", provider)
    report.add("SMS_API_URL", _redact(_safe_url(url)))
    for name, value in secrets.items():
        report.add(name, "set (not shown)" if value else "(empty)")
    report.add("SMS_SENDER_ID", _redact(sender_id) or "(the account's default)")
    report.add("SMS_ENABLED", "on" if enabled else "OFF")
    for name in (
        "SMS_PHONE_FORMAT",
        "SMS_MAX_CHARS",
        "SMS_RETRY_MAX",
        "OTP_TTL_MINUTES",
        "OTP_LENGTH",
        "OTP_MAX_ATTEMPTS",
        "OTP_RESEND_SECONDS",
        "OTP_MAX_PER_HOUR",
        "OTP_MAX_SMS_PER_PHONE_PER_HOUR",
    ):
        report.add(name, getattr(settings, name, ""))
    if provider != "cloudxino":
        report.problems.append(
            f"SMS_PROVIDER is {provider!r}: no real message will be sent (set cloudxino)."
        )
    fault = cloudxino_url_fault(url)
    if fault:
        report.problems.append(fault)
    for name, value in secrets.items():
        if not value:
            report.problems.append(f"{name} is empty.")
    if not enabled:
        report.problems.append("The setting SMS_ENABLED is off: no text message is sent.")
    numbers, unread = sms.only_to()
    report.add(
        "SMS_ONLY_TO",
        ", ".join(f"…{n[-3:]}" for n in sorted(numbers)) or ("(none)" if not unread else ""),
    )
    if unread:
        report.problems.append(f"SMS_ONLY_TO has {len(unread)} entry that is no mobile number.")
    if numbers or unread:
        report.warnings.append(
            "SMS_ONLY_TO is set: only these numbers are texted. Empty it after the test."
        )
    else:
        report.warnings.append(
            "SMS_ONLY_TO is empty: any number in the database can be texted (and costs money)."
        )
    if not _setting("SMS_LOW_CREDIT_ALERT_EMAIL"):
        report.warnings.append(
            "SMS_LOW_CREDIT_ALERT_EMAIL is empty: a refused gateway is reported in the app only."
        )


def _connection(report: Report) -> None:
    parts = urlsplit(_setting("SMS_API_URL"))
    if not parts.hostname:
        report.add("gateway", "not checked (no URL)")
        return
    port = parts.port or 443
    fault = reach(parts.hostname, port)
    report.add("gateway", f"{parts.hostname}:{port} {'NOT reachable' if fault else 'reachable'}")
    if fault:
        report.problems.append(f"Cannot reach {parts.hostname}:{port} ({fault}).")


def _processes(report: Report) -> None:
    try:
        health.check_celery()
        worker = True
    except Exception:  # a broker that is down is the same answer: nothing will send
        worker = False
    report.add("worker", "answers" if worker else "NO answer")
    if not worker:
        report.problems.append("No Celery worker answered: no message leaves the outbox.")
    seen = sms.last_sweep()
    if seen is None or timezone.now() - seen["at"] > SWEEP_FRESH:
        report.add("beat", "no SMS sweep in the last minutes")
        report.problems.append(
            "The every-minute SMS sweep has not run: beat (or the worker) is stopped, or was "
            "started less than a minute ago. Retries would not go out."
        )
        return
    report.add("beat", f"SMS sweep ran at {timezone.localtime(seen['at']):%H:%M:%S}")
    here = _setting("SMS_PROVIDER") or "mock"
    if seen["provider"] != here:
        report.problems.append(
            f"The worker runs with SMS_PROVIDER={seen['provider']!r}, this container with "
            f"{here!r}: recreate the containers (docker compose up -d)."
        )


def _last_rows(report: Report) -> None:
    for row in SmsMessage.objects.order_by("-created_at", "-id")[:5]:
        line = (
            f"{timezone.localtime(row.created_at):%d %b %H:%M:%S}  {row.status:<16} "
            f"tries={row.attempts}  {row.event_code or row.purpose or '-'}"
        )
        if row.status != SmsStatus.SENT and row.error:
            line += f"  ({_redact(row.error)[:80]})"
        report.rows.append(line)


def run() -> Report:
    report = Report()
    _configuration(report)
    _connection(report)
    _processes(report)
    _last_rows(report)
    return report
