"""Which UI style people see (X12.1): the public values, and the rule that the default style is
always one of the styles on offer. The styles themselves are CSS in the frontend
(``frontend/src/shared/style``)."""

from datetime import date
from typing import Any

from . import settings_store
from .exceptions import BusinessRuleError
from .settings_registry import UI_STYLE_CLASSIC, UI_STYLES

DEFAULT_KEY = "UI_STYLE_DEFAULT"
ENABLED_KEY = "UI_STYLES_ENABLED"
SWITCH_KEY = "UI_STYLE_USER_SWITCH"
CHECKED_KEYS = frozenset({DEFAULT_KEY, ENABLED_KEY})


def public() -> dict[str, Any]:
    """What every page needs before anyone is signed in. A stored combination that no longer fits
    (the default left out of the list) is answered with a style that is on offer."""
    stored = settings_store.get_value(ENABLED_KEY)
    enabled = [s for s in UI_STYLES if s in stored] or [UI_STYLE_CLASSIC]
    default = settings_store.get_value(DEFAULT_KEY)
    from . import theme_selectors  # the models are not ready when this module is first imported

    return {
        "default": default if default in enabled else enabled[0],
        "enabled": enabled,
        "user_switch": bool(settings_store.get_value(SWITCH_KEY)),
        # fonts the published looks name, per style (the apps load them with the style's own)
        "fonts": theme_selectors.published_fonts(),
    }


def check(key: str, value: Any, start: date) -> Any:
    """``value`` of one of ``CHECKED_KEYS`` from ``start``, in its stored form, or an error when it
    would leave the default style out of the list on offer then or at a later scheduled change.

    Call inside ``transaction.atomic()``: both settings are locked, always in the same order, so
    two administrators cannot each pass the check against the other's old value."""
    enabled_rows = settings_store.ensure_base(ENABLED_KEY)
    default_rows = settings_store.ensure_base(DEFAULT_KEY)

    def from_start(rows: list[Any]) -> list[Any]:
        return [r.value for r in rows if r.effective_to is None or r.effective_to > start]

    if key == ENABLED_KEY:
        value = [s for s in UI_STYLES if s in value]
        if not value or any(default not in value for default in from_start(default_rows)):
            raise BusinessRuleError.from_code("UI_STYLE_DEFAULT_NOT_ENABLED")
    elif any(value not in enabled for enabled in from_start(enabled_rows)):
        raise BusinessRuleError.from_code("UI_STYLE_DEFAULT_NOT_ENABLED")
    return value
