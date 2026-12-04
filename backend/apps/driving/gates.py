"""The gates of the driving licence's own chain (X6.2).

* ``EXAM_SETTLED``: the exam is over for the application — it was passed, or the attempts were
  used up. It opens the next stage of the chain when the applicant passed; when the attempts ran
  out the application is rejected instead (the learner permit stays valid, ADR-X53).

The gate is registered from the driving module's own ``AppConfig.ready`` — the module owns the
rule, so it registers it.
"""

from typing import Any

from apps.workflow import gates


def exam_settled(app: Any) -> bool:
    """Whether the driving exam is settled for the application."""
    from . import exam

    return exam.exam_settled(app)


def register() -> None:
    gates.register("EXAM_SETTLED", exam_settled, "GATE_EXAM_SETTLED")
