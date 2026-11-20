"""Personal-data helpers (redaction only; NID encryption arrives with persons in P2.1)."""

from collections.abc import Iterable
from typing import Any

REDACTED = "<redacted>"


def redact(value: Any, keys: Iterable[str]) -> Any:
    """Copy of ``value`` with each dict entry whose key is in ``keys`` set to ``"<redacted>"``.

    Works recursively through dicts and lists; key matching is case-insensitive. The input is not
    modified.
    """
    wanted = {k.lower() for k in keys}

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: (REDACTED if str(k).lower() in wanted else walk(v)) for k, v in node.items()}
        if isinstance(node, list | tuple):
            return [walk(v) for v in node]
        return node

    return walk(value)
