"""The real SMS providers.

**sendmysms.net (X8.2)** — ``POST {SMS_API_URL}`` form-encoded with ``user``, ``key``, ``to`` and
``msg``; the response is JSON:

* ``{"status": "OK", "response": "The SMS has been sent successfully."}`` — accepted;
* ``{"status": "ERROR", "response": "..."}`` — refused. The words say which kind of refusal:
  ``Wrong username or API-Key`` and ``You do not have enough SMS credit`` are the **provider's
  fault** (retrying cannot help, so the caller stops and alerts the administrator);
  ``Incorrect phone number`` and ``Message can not be blank`` are **permanent** for this message.

The request is a **POST** by default, so the API key never appears in a URL or in an access log.
``SMS_HTTP_METHOD=GET`` is allowed, and then the URL is never logged either.

**BulkSMSBD (https://bulksmsbd.net)** still needs an approved sender id, so it stays a stub.

The key is never logged, and neither is the request: the logs carry the outcome and the provider's
own words, nothing else.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import requests
from django.conf import settings

from .base import NotConfigured, SmsOutcome, SmsResult

logger = logging.getLogger(__name__)

#: the provider's own error words, and what each one means for us (X8.2).
PROVIDER_FAULT_MESSAGES = (
    "wrong username or api-key",
    "you do not have enough sms credit",
)
PERMANENT_MESSAGES = (
    "incorrect phone number",
    "message can not be blank",
)


def _classify(response_text: str) -> SmsOutcome:
    """What the provider's words mean: a fault of theirs, a permanent refusal, or an error."""
    text = response_text.strip().lower()
    if any(marker in text for marker in PROVIDER_FAULT_MESSAGES):
        return SmsOutcome.PROVIDER_FAULT
    if any(marker in text for marker in PERMANENT_MESSAGES):
        return SmsOutcome.PERMANENT
    # any other ERROR is the provider refusing for a reason we do not know: do not retry forever
    return SmsOutcome.PERMANENT


class BulkSmsBdSender:
    """BulkSMSBD (https://bulksmsbd.net). Needs ``SMS_API_KEY`` and an approved sender id."""

    def send(self, to: str, text: str, sender: str) -> SmsResult:
        raise NotConfigured("BulkSMSBD is not set up yet (phase I)")


class SendMySmsSender:
    """SendMySMS (https://sendmysms.net) — the real adapter of X8.2.

    ``to`` is the international number; it is normalised and then sent in the form
    ``SMS_PHONE_FORMAT`` asks for. The text is cut to ``SMS_MAX_CHARS`` as a last guard (the
    caller already cuts it).
    """

    def send(self, to: str, text: str, sender: str) -> SmsResult:
        url = str(getattr(settings, "SMS_API_URL", "") or "").strip()
        user = str(getattr(settings, "SMS_API_USER", "") or "").strip()
        key = str(getattr(settings, "SMS_API_KEY", "") or "").strip()
        if not (url and user and key):
            raise NotConfigured("sendmysms needs SMS_API_URL, SMS_API_USER and SMS_API_KEY")
        number = self._number(to)
        if not number:
            # X10.7: refused here, so a number we cannot read never reaches the paid gateway
            return SmsResult(SmsOutcome.PERMANENT, "Incorrect phone number (not sent)")
        body = self._text(text)
        method = str(getattr(settings, "SMS_HTTP_METHOD", "POST") or "POST").upper()
        try:
            if method == "GET":
                # the key is in the query string, so the URL is never logged
                response = requests.get(
                    url,
                    params={"user": user, "key": key, "to": number, "msg": body},
                    timeout=self._timeout(),
                )
            else:
                response = requests.post(
                    url,
                    data={"user": user, "key": key, "to": number, "msg": body},
                    timeout=self._timeout(),
                )
        except requests.RequestException as exc:
            # a timeout or a network fault: the same message may work a moment later
            logger.warning("sendmysms: the request failed (%s)", type(exc).__name__)
            return SmsResult(SmsOutcome.RETRY, type(exc).__name__)
        if response.status_code >= 500:
            logger.warning("sendmysms: the gateway answered HTTP %s", response.status_code)
            return SmsResult(SmsOutcome.RETRY, f"HTTP {response.status_code}")
        return self._read(response)

    # ------------------------------------------------------------------ the parts

    def _read(self, response: Any) -> SmsResult:
        """The gateway's answer: JSON with a ``status`` and a ``response``."""
        try:
            data = json.loads(response.text)
        except ValueError, AttributeError:
            logger.warning("sendmysms: the answer was not JSON")
            return SmsResult(SmsOutcome.RETRY, "not JSON")
        if not isinstance(data, dict):
            return SmsResult(SmsOutcome.RETRY, "not an object")
        status = str(data.get("status", "") or "").strip().upper()
        text = str(data.get("response", "") or "").strip()
        if status == "OK":
            return SmsResult(SmsOutcome.OK, text)
        if not status:
            return SmsResult(SmsOutcome.RETRY, "no status")
        return SmsResult(_classify(text), text)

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
