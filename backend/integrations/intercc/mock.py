"""Mock inter-City-Corporation registry (dev and tests): every NID has 0 registrations elsewhere
unless a test or a developer sets a number with ``set_count``."""

_counts: dict[str, int] = {}


def set_count(nid_hash: str, count: int) -> None:
    _counts[nid_hash] = count


def reset() -> None:
    _counts.clear()


class MockInterCcRegistry:
    def count_registrations(self, nid_hash: str) -> int:
        return _counts.get(nid_hash, 0)
