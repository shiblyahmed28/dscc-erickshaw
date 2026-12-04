"""Issue of the learner permit (X6.1, REVISION_X §8.3 steps 1 to 4).

The permit is a ``licensing.Licence`` of the kind ``LEARNER``: the number and the validity come
from the settings (``LICENCE_NUMBER_PATTERN_LEARNER``, ``LICENCE_VALIDITY_LEARNER`` 90 days), the
PDF carries the photo, the QR and the note "for learning only".

It is idempotent: an application that already has its permit returns it. The learner fee must
still stand: a reversed or refunded payment stops the issue.
"""

import logging
from typing import Any

from apps.core.exceptions import ConflictError
from apps.finance.enums import InvoiceStatus
from apps.workflow.enums import ApplicationType

logger = logging.getLogger(__name__)

TYPE = ApplicationType.DRIVING_LICENCE
LEARNER_FEE = "DL_LEARNER"


def permit_of(app: Any) -> Any:
    """The permit of an application, when it has one."""
    from apps.licensing.enums import LicenceKind
    from apps.licensing.models import Licence

    return Licence.objects.filter(source_application=app, kind=LicenceKind.LEARNER).first()


def _assert_fee_stands(app: Any) -> None:
    """The learner fee must have been paid: a payment reversed or refunded after it moved the
    application on stops the issue."""
    owed = [
        invoice
        for invoice in app.invoices.all()
        if invoice.status not in (InvoiceStatus.PAID, InvoiceStatus.CANCELLED)
        and invoice.lines.filter(code=LEARNER_FEE).exists()
    ]
    if owed:
        raise ConflictError.from_code("DL_FEE_NOT_PAID")


def on_issue_stage(app: Any, step: Any, actor: Any) -> bool:
    """The ``ISSUE_LICENCE`` stage: the learner permit, held by the applicant."""
    from apps.licensing import application_issue

    if permit_of(app) is not None:
        return True  # idempotent: a repeat of the stage does nothing
    _assert_fee_stands(app)
    licence = application_issue.issue_for_application(app, actor)
    if licence is None:
        return False
    from . import notifications

    notifications.emit_approved(application=app, actor=actor)
    return True
