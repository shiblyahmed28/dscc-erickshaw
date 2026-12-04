"""The end of a garage or charging point licence (X7.2; REVISION_X §8.4 item 5).

When the licence expires:

* the **garage is hidden from new applications** — the pickers offer only garages whose licence
  has not ended (``geo.selectors.pickable_garages``; the place's own ``licence_valid_to`` is the
  mirror of the licence's last day, kept in step by the renewal hook);
* the **vehicles linked to it are flagged** on the officer lists (``fleet.selectors`` annotates
  the last day of the garage's licence, ``fleet.serializers`` turns it into the flag);
* the **owner is told** — the generic ``licence.expired`` event already reaches the holder, and
  the module adds its own event so the message names the garage.

Nothing here is a job of its own: the nightly ``licensing.daily`` job expires the licence and
emits ``licence.expired``; this module listens.
"""

import logging
from typing import Any

from apps.core import events

logger = logging.getLogger(__name__)

# X7.2: the module's own expiry event (the owner is told that the garage licence has ended)
LICENCE_EXPIRED = "garage.licence_expired"

# the licence kinds of this module
KINDS = ("GARAGE", "CHARGING")


def emit_licence_expired(*, licence: Any) -> None:
    """The licence has ended: the owner is told the number and the day it ended."""
    events.emit(
        LICENCE_EXPIRED,
        payload={
            "licence_id": str(licence.pk),
            "licence_no": licence.licence_no,
            "licence_kind": licence.kind,
            "valid_until": licence.valid_until.isoformat() if licence.valid_until else "",
        },
        actor=None,
    )


@events.subscriber("licence.expired")
def on_licence_expired(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """A licence of this module expired: the owner is told. The licences of the other modules are
    left alone (they keep the generic ``licence.expired`` message)."""
    from apps.licensing.models import Licence

    licence_id = payload.get("licence")
    if not licence_id:
        return
    licence = Licence.objects.filter(pk=licence_id).first()
    if licence is None or licence.kind not in KINDS:
        return
    emit_licence_expired(licence=licence)
