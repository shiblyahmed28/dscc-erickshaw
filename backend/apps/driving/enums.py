"""Names of the driving licence module's own (X6.1, X6.2).

The application type, the licence kind and the fee code are the shared ones of the workflow and
the licensing engines; only what is the module's own lives here.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.workflow.enums import ApplicationType, Channel

# the application this module owns: the learner permit
TYPE = ApplicationType.DRIVING_LICENCE
# the kind of licence it issues (X6.2 adds the exam, X6.3 the driving licence)
KIND = "LEARNER"
# the fee the learner pays after the submit (the prompt's Decisions table)
FEE = "DL_LEARNER"
# the per-NID limit kind the application counts against (REVISION_X §6)
LIMIT_KIND = "DRIVING"
# the channel a counter application comes from
CHANNELS = (Channel.ONLINE, Channel.COUNTER)


class ExamOutcome(models.TextChoices):
    """How an exam attempt ended (X6.2).

    ``ABSENT`` is the applicant not coming to the exam; whether it counts as an attempt is the
    setting ``DL_MISSED_COUNTS_AS_ATTEMPT``.
    """

    PASS = "PASS", _("Pass")
    FAIL = "FAIL", _("Fail")
    ABSENT = "ABSENT", _("Absent")
