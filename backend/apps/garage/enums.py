"""Names of the garage and charging point licence module's own (X7.1).

The application type, the licence kinds and the fee codes are the shared ones of the workflow
and the licensing engines; only what the module's own lives here.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.workflow.enums import ApplicationType, Channel

# the application this module owns (one application covers a garage and/or a charging point)
TYPE = ApplicationType.GARAGE_LICENCE
# the licence kinds it may issue (REVISION_X §7): a garage, a charging point, or both
KIND_GARAGE = "GARAGE"
KIND_CHARGING = "CHARGING"
# the fee paid before the form opens (REVISION_X §8.4 item 1)
FEE = "GAR_APP"
# the per-NID limit kinds the application counts against (REVISION_X §6): a garage **and/or** a
# charging point, so the limit depends on the ticks (X7.1)
LIMIT_KINDS = (KIND_GARAGE, KIND_CHARGING)
# the channel a counter application comes from
CHANNELS = (Channel.ONLINE, Channel.COUNTER)


class ChargerType(models.TextChoices):
    """How a charging point charges (the form's own list; the DSCC may add to it later)."""

    AC = "AC", _("AC charger")
    DC = "DC", _("DC charger")
    AC_DC = "AC_DC", _("AC and DC charger")


class OwnershipBasis(models.TextChoices):
    """How the applicant holds the premises (own or rent; Rule 11(3))."""

    OWN = "OWN", _("Own")
    RENT = "RENT", _("Rent")
