"""JSON Schema for the value of every regulatory rule code (docs/BUSINESS_RULES.md §2).

Used on save (unknown codes and malformed values are refused) and later by the P1.4 editor.
"""

from typing import Any

import jsonschema

from .exceptions import BusinessRuleError

_INT = {"type": "integer", "minimum": 0}
_POSITIVE_INT = {"type": "integer", "minimum": 1}
_BOOL = {"type": "boolean"}
_INT_LIST = {"type": "array", "items": _POSITIVE_INT, "minItems": 1, "uniqueItems": True}

SCHEMAS: dict[str, dict[str, Any]] = {
    "MIN_AGE": _POSITIVE_INT,
    "MIN_DRIVER_AGE": _POSITIVE_INT,
    "MAX_REG_PER_NID": {
        "type": "object",
        "properties": {"limit": _POSITIVE_INT, "mode": {"enum": ["WARN", "BLOCK"]}},
        "required": ["limit", "mode"],
        "additionalProperties": False,
    },
    "REG_VALIDITY_YEARS": _POSITIVE_INT,
    "ECONOMIC_LIFE_YEARS": _POSITIVE_INT,
    # FITNESS_VALIDITY_MONTHS is **not** here: it is a Police master setting (ADR-W-015, decided in
    # "docs/DECISIONS.md" — X9.1 H.4 (2)). The rule-table copy was dead: nothing read it, the
    # certificate's validity comes from ``settings_store.get_value`` (compliance/services.py).
    "DECISION_SLA_WD": _POSITIVE_INT,
    "REJECTION_NOTICE_WD": _POSITIVE_INT,
    "APPEAL_WINDOW_WD": _POSITIVE_INT,
    "MAX_SPEED_KMH": _POSITIVE_INT,
    "SLOW_AREA_SPEED_KMH": _POSITIVE_INT,
    "HORN_MAX_DB": _POSITIVE_INT,
    "RENEWAL_REMINDER_DAYS": _INT_LIST,
    "RENEWAL_GRACE_DAYS": _INT,
    "OBSERVED_WINDOW_HOURS": _POSITIVE_INT,
    "ACTIVE_WINDOW_DAYS": _POSITIVE_INT,
    "INSURANCE_REQUIRED": _BOOL,
    "FITNESS_FEE_BEFORE_INSPECTION": _BOOL,
    "REFUND_WINDOW_DAYS_AFTER_PAYMENT": _INT,
    "REFUND_REQUIRES_TWO_PEOPLE": _BOOL,
    "REFUNDABLE_FEE_CODES": {
        "type": "array",
        "items": {"type": "string", "minLength": 1},
        "uniqueItems": True,
    },
    "NID_VERIFY_MODE": {"enum": ["off", "manual", "api"]},
}


def validate_rule_value(code: str, value: Any) -> None:
    """Raise BusinessRuleError (RULE_INVALID) when the code is unknown or the value malformed."""
    schema = SCHEMAS.get(code)
    if schema is None:
        raise BusinessRuleError.from_code("RULE_UNKNOWN", code=code)
    try:
        jsonschema.validate(value, schema)
    except jsonschema.ValidationError as exc:
        raise BusinessRuleError.from_code(
            "RULE_INVALID", code=code, data={"reason": exc.message}
        ) from exc
    if isinstance(value, bool) != (schema.get("type") == "boolean"):
        # jsonschema accepts True for "integer"; a boolean is never a valid number here
        raise BusinessRuleError.from_code("RULE_INVALID", code=code)
