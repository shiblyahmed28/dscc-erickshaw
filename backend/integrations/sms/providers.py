"""The real SMS providers.

**CloudXino (https://sms.cloudxino.com/docs)** — ``POST {SMS_API_URL}`` with a JSON body
(``to``, ``message`` and, only when ``SMS_SENDER_ID`` is set, ``from``). The key and the secret
travel in the headers ``X-API-Key`` and ``X-API-Secret``. The answers:

* ``202`` with ``messages`` — accepted (queued at the gateway);
* ``202`` with the number in ``rejected`` — **permanent** for this message;
* any refusal is ``{"error": {"code": "...", "message": "..."}}``. The **code** says what it means:
  a wrong key, no credit, a blocked address or sender id and the used-up daily limit are the
  **provider's fault** (retrying cannot help, so the caller stops and alerts the administrator);
  ``validation_error`` is permanent for this message; ``rate_limited`` is tried again.

The vendor also accepts the key in a query string; that is never used here, so the key cannot land
in a URL or an access log. A redirect is not followed, so the headers go to the vendor only.

**BulkSMSBD (https://bulksmsbd.net)** still needs an approved sender id, so it stays a stub.

Neither the key, the secret nor the request is ever logged: the logs carry the outcome and the
error code, nothing else.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

import requests
from django.conf import settings

from .base import NotConfigured, SmsOutcome, SmsResult

logger = logging.getLogger(__name__)

#: the vendor's domain: the key and the secret are sent nowhere else
CLOUDXINO_DOMAIN = "cloudxino.com"

#: what each error code of the vendor means for us
ERROR_OUTCOMES = {
    "unauthorized": SmsOutcome.PROVIDER_FAULT,
    "insufficient_balance": SmsOutcome.PROVIDER_FAULT,
    "ip_not_whitelisted": SmsOutcome.PROVIDER_FAULT,
    "sender_id_not_allowed": SmsOutcome.PROVIDER_FAULT,
    "sender_id_blocked": SmsOutcome.PROVIDER_FAULT,
    "account_suspended": SmsOutcome.PROVIDER_FAULT,
    "daily_limit_exceeded": SmsOutcome.PROVIDER_FAULT,
    "validation_error": SmsOutcome.PERMANENT,
    "rate_limited": SmsOutcome.RETRY,
}

#: for an error code we do not know: what the HTTP status says
STATUS_OUTCOMES = {
    401: SmsOutcome.PROVIDER_FAULT,
    402: SmsOutcome.PROVIDER_FAULT,
    403: SmsOutcome.PROVIDER_FAULT,
    404: SmsOutcome.PROVIDER_FAULT,  # the address in SMS_API_URL is wrong
    429: SmsOutcome.RETRY,
}


def cloudxino_url_fault(url: str) -> str:
    """Why ``url`` may not be given the key; empty when it may."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() != "https":
        return "SMS_API_URL must start with https:// (the key is sent to it)."
    if host != CLOUDXINO_DOMAIN and not host.endswith(f".{CLOUDXINO_DOMAIN}"):
        return f"SMS_API_URL must be an address of {CLOUDXINO_DOMAIN} (the key is sent to it)."
    return ""


class BulkSmsBdSender:
    """BulkSMSBD (https://bulksmsbd.net). Needs ``SMS_API_KEY`` and an approved sender id."""

    def send(self, to: str, text: str, sender: str) -> SmsResult:
        raise NotConfigured("BulkSMSBD is not set up yet (phase I)")


class CloudXinoSender:
    """CloudXino SMS (https://sms.cloudxino.com) — the gateway in use since 2026-12-25.

    ``to`` is the international number; it is normalised and then sent in the form
    ``SMS_PHONE_FORMAT`` asks for. The text is cut to ``SMS_MAX_CHARS`` as a last guard (the
    caller already cuts it). ``sender`` is our own name for the log: the gateway takes only a
    sender id it has approved, so the name shown on the phone is ``SMS_SENDER_ID`` or, when that is
    empty, the account's default.
    """

    def send(self, to: str, text: str, sender: str) -> SmsResult:
        url = str(getattr(settings, "SMS_API_URL", "") or "").strip()
        key = str(getattr(settings, "SMS_API_KEY", "") or "").strip()
        secret = str(getattr(settings, "SMS_API_SECRET", "") or "").strip()
        if not (url and key and secret):
            raise NotConfigured("cloudxino needs SMS_API_URL, SMS_API_KEY and SMS_API_SECRET")
        fault = cloudxino_url_fault(url)
        if fault:
            raise NotConfigured(fault)
        number = self._number(to)
        if not number:
            # X10.7: refused here, so a number we cannot read never reaches the paid gateway
            return SmsResult(SmsOutcome.PERMANENT, "Incorrect phone number (not sent)")
        body = {"to": number, "message": self._text(text)}
        sender_id = str(getattr(settings, "SMS_SENDER_ID", "") or "").strip()
        if sender_id:
            body["from"] = sender_id
        try:
            response = requests.post(
                url,
                json=body,
                headers={"X-API-Key": key, "X-API-Secret": secret},
                timeout=self._timeout(),
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            # a timeout or a network fault: the same message may work a moment later
            logger.warning("cloudxino: the request failed (%s)", type(exc).__name__)
            return SmsResult(SmsOutcome.RETRY, type(exc).__name__)
        return self._read(response)

    # ------------------------------------------------------------------ the parts

    def _read(self, response: Any) -> SmsResult:
        """What the gateway's answer means for this message."""
        status = int(response.status_code)
        try:
            data = response.json()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            data = {}
        if status >= 400:
            return self._refusal(status, data)
        if not 200 <= status < 300:
            logger.warning("cloudxino: the gateway answered HTTP %s", status)
            return SmsResult(SmsOutcome.RETRY, f"HTTP {status}")
        messages = data.get("messages")
        if isinstance(messages, list) and messages and isinstance(messages[0], dict):
            state = str(messages[0].get("status") or "queued")
            text = f"{state} (message {messages[0].get('id') or '-'})"
            if state in ("failed", "rejected"):
                return SmsResult(SmsOutcome.PERMANENT, text)
            return SmsResult(SmsOutcome.OK, text)
        if data.get("rejected"):
            return SmsResult(SmsOutcome.PERMANENT, "The gateway rejected the number")
        logger.warning("cloudxino: the answer could not be read")
        return SmsResult(SmsOutcome.RETRY, "unreadable answer")

    def _refusal(self, status: int, data: dict[str, Any]) -> SmsResult:
        error = data.get("error")
        error = error if isinstance(error, dict) else {}
        code = str(error.get("code") or "").strip()
        words = str(error.get("message") or "").strip()
        logger.warning("cloudxino: refused with HTTP %s %s", status, code[:60])
        text = ": ".join(part for part in (code, words) if part) or f"HTTP {status}"
        if status >= 500:
            return SmsResult(SmsOutcome.RETRY, text)
        # a refusal we do not know is not repeated for ever
        fallback = STATUS_OUTCOMES.get(status, SmsOutcome.PERMANENT)
        return SmsResult(ERROR_OUTCOMES.get(code, fallback), text)

    def _number(self, to: str) -> str:
        """The number in the form the gateway wants: ``LOCAL`` (``01XXXXXXXXX``) or ``E164``
        (``8801XXXXXXXXX``, no plus).

        A number we cannot read comes back as an empty string: ``send`` refuses it without calling
        the gateway, permanently for this message (the caller does not retry it).
        """
        from apps.iam.contact import ContactError, normalise_mobile

        try:
            normalised = normalise_mobile(to)
        except ContactError:
            # a number we cannot read is permanent for this message
            return ""
        if not normalised:
            return ""
        local = "0" + normalised[4:]
        if str(getattr(settings, "SMS_PHONE_FORMAT", "LOCAL") or "LOCAL").upper() == "E164":
            return normalised[1:]
        return local

    def _text(self, text: str) -> str:
        """The text, cut to the widest limit as a last guard (the caller already cuts it).

        The cut is the safe one (``integrations.sms.text``): at a word boundary and never inside a
        number, so a one-time code or an application number survives even here.
        """
        from .text import cut, limit

        # X10.3 audit (block A5): the caller cuts each text to its own limit, and a link text (the
        # set-password SMS) may be longer than the plain one; this guard must not cut its URL
        widest = max(limit(), int(getattr(settings, "SMS_LINK_MAX_CHARS", 0) or 0))
        return cut(str(text or ""), widest)

    def _timeout(self) -> float:
        return float(getattr(settings, "SMS_TIMEOUT_SECONDS", 10) or 10)
