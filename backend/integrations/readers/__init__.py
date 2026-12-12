"""UHF reader adapters (X13.4, ADR-X114): one generic HTTP adapter now; a vendor adds its own beside
it and registers it here."""

from .base import RawRead, ReaderAdapter, ReaderAuthError, ReaderPayloadError
from .generic_http import GenericHttpAdapter, sign

ADAPTERS: dict[str, ReaderAdapter] = {GenericHttpAdapter.name: GenericHttpAdapter()}


def get_adapter(name: str) -> ReaderAdapter | None:
    return ADAPTERS.get(name)


__all__ = [
    "ADAPTERS",
    "GenericHttpAdapter",
    "RawRead",
    "ReaderAdapter",
    "ReaderAuthError",
    "ReaderPayloadError",
    "get_adapter",
    "sign",
]
