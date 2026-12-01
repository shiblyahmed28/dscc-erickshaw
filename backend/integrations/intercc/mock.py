"""In-memory national hub for development and tests (``HUB_ENABLED=false``): nothing leaves the
server. A test sets another city's count with ``set_count``, makes the hub "down" with
``set_down(True)`` and reads what was reported in ``reports``."""

from .base import HubUnavailable, Totals

_counts: dict[tuple[str, str, str], int] = {}  # (nid_hash, kind, city) -> count
_state = {"down": False}
reports: list[dict[str, object]] = []  # every payload this process sent, for tests


def set_count(nid_hash: str, count: int, *, kind: str = "ERICKSHAW", city: str = "DNCC") -> None:
    _counts[(nid_hash, kind, city)] = count


def set_down(down: bool = True) -> None:
    _state["down"] = down


def reset() -> None:
    _counts.clear()
    reports.clear()
    _state["down"] = False


class MockInterCcRegistry:
    def totals(self, nid_hash: str) -> Totals:
        if _state["down"]:
            raise HubUnavailable("mock hub is down")
        out: Totals = {}
        for (digest, kind, city), count in _counts.items():
            if digest == nid_hash and count:
                out.setdefault(kind, {})[city] = count
        return out

    def report(self, *, city: str, nid_hash: str, kind: str, count: int) -> None:
        if _state["down"]:
            raise HubUnavailable("mock hub is down")
        payload = {"city": city, "nid_hash": nid_hash, "kind": kind, "count": count}
        reports.append(payload)
        _counts[(nid_hash, kind, city)] = count
