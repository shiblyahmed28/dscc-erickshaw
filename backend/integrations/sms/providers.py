"""Real SMS providers (W2.2): stubs until the contracts exist (phase I). Each one raises
``NotConfigured`` so a message stays queued and is retried, never silently dropped."""

from .base import NotConfigured


class BulkSmsBdSender:
    """BulkSMSBD (https://bulksmsbd.net). Needs ``SMS_API_KEY`` and an approved sender id."""

    def send(self, to: str, text: str, sender: str) -> None:
        raise NotConfigured("BulkSMSBD is not set up yet (phase I)")


class SendMySmsSender:
    """SendMySMS. Needs ``SMS_API_KEY`` and an approved sender id."""

    def send(self, to: str, text: str, sender: str) -> None:
        raise NotConfigured("SendMySMS is not set up yet (phase I)")
