from datetime import date


class IsoDateConverter:
    """``<date:day>`` in a URL: ``2026-12-16`` (an invalid date does not match, so it is a 404)."""

    regex = r"\d{4}-\d{2}-\d{2}"

    def to_python(self, value: str) -> date:
        return date.fromisoformat(value)

    def to_url(self, value: date) -> str:
        return value.isoformat()
