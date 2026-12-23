"""``refused("CODE", service, ...)``: the call is refused with exactly that code (G-018)."""

from collections.abc import Callable
from typing import Any

import pytest

from apps.core.exceptions import BusinessRuleError


def refused(expected: str, call: Callable[..., Any], /, *args: Any, **kwargs: Any) -> None:
    with pytest.raises(BusinessRuleError) as e:
        call(*args, **kwargs)
    assert e.value.code == expected, e.value.code
