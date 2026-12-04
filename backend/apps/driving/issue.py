"""Issue of the driving licence (X6.1, X6.3; REVISION_X §8.3 steps 1 to 7).

The chain issues **twice** (X6.3):

* the first issue is the **learner permit** — a ``licensing.Licence`` of the kind ``LEARNER``:
  the number and the validity come from the settings (``LICENCE_NUMBER_PATTERN_LEARNER``,
  ``LICENCE_VALIDITY_LEARNER`` 90 days), the PDF carries the photo, the QR and the note "for
  learning only";
* the second issue is the **driving licence** — the same record of the kind ``DRIVING``, valid
  ``LICENCE_VALIDITY_DRIVING`` (60 months), whose PDF carries the photo, the QR and the note
  "এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়" (REVISION_X §7). Issuing it closes the learner permit
  (ADR-X54, the human's decision of 2026-12-04).

Which of the two is wanted is decided by asking the application what it already holds: no permit
yet means the permit, a permit already means the driving licence. Both are idempotent — an
application that already has the licence returns it. The fee of the stage must still stand: a
payment reversed or refunded after it moved the application on stops the issue.
"""

import logging
from typing import Any

from django.db import transaction

from apps.core.exceptions import ConflictError
from apps.finance.enums import InvoiceStatus
from apps.workflow.enums import ApplicationType

logger = logging.getLogger(__name__)

TYPE = ApplicationType.DRIVING_LICENCE
LEARNER_FEE = "DL_LEARNER"
LICENCE_FEE = "DL_LIC"

# the kinds the module issues: the permit first, the driving licence last
PERMIT_KIND = "LEARNER"
DRIVING_KIND = "DRIVING"

# why the learner permit is closed when the driving licence takes its place (ADR-X54)
SUPERSEDED_REASON = "DL_SUPERSEDED_BY_DRIVING_LICENCE"


def permit_of(app: Any) -> Any:
    """The permit of an application, when it has one."""
    from apps.licensing.models import Licence

    return Licence.objects.filter(source_application=app, kind=PERMIT_KIND).first()


def driving_licence_of(app: Any) -> Any:
    """The DRIVING licence of an application, when it has one."""
    from apps.licensing.models import Licence

    return Licence.objects.filter(source_application=app, kind=DRIVING_KIND).first()


def _assert_fee_stands(app: Any, fee_code: str) -> None:
    """The fee of the stage must have been paid: a payment reversed or refunded after it moved
    the application on stops the issue."""
    owed = [
        invoice
        for invoice in app.invoices.all()
        if invoice.status not in (InvoiceStatus.PAID, InvoiceStatus.CANCELLED)
        and invoice.lines.filter(code=fee_code).exists()
    ]
    if owed:
        raise ConflictError.from_code("DL_FEE_NOT_PAID")


def _issue_permit(app: Any, actor: Any) -> bool:
    """The first issue: the learner permit."""
    from apps.licensing import application_issue

    if permit_of(app) is not None:
        return True  # idempotent: a repeat of the stage does nothing
    _assert_fee_stands(app, LEARNER_FEE)
    # the photo first: the permit PDF is rendered after the transaction commits, and it prints
    # the person's photo (X6.1 audit)
    _put_photo_on_person(app=app, actor=actor)
    licence = application_issue.issue_for_application(app, actor)
    if licence is None:
        return False
    from . import notifications

    notifications.emit_approved(application=app, actor=actor)
    return True


def close_permit(*, actor: Any, app: Any, request: Any = None) -> Any:
    """Close the learner permit when the driving licence is issued (ADR-X54).

    The permit goes ``ACTIVE → CLOSED`` with a ``CLOSED`` event and a reason. It stays readable:
    the citizen's licence list still shows it, its own PDF says "closed", and the driving licence
    is the only live one.
    """
    from apps.licensing import services as licensing_services
    from apps.licensing.enums import LicenceStatus

    permit = permit_of(app)
    if permit is None or permit.status == LicenceStatus.CLOSED:
        return permit
    return licensing_services.close(
        actor=actor,
        licence=permit,
        reason=SUPERSEDED_REASON,
        request=request,
        data={"by": "DRIVING_LICENCE"},
    )


def _link_driver_profile(*, app: Any, actor: Any, request: Any = None) -> Any:
    """The driver profile of the applicant, created if it is missing (REVISION_X §8.3 step 7).

    The licence's holder is the person; the driver profile is the person seen from the driver's
    side, so the profile and the licence are one thing seen twice.
    """
    from apps.person import services as person_services

    applicant = app.applicant_person
    if applicant is None:
        return None
    return person_services.ensure_driver_profile(actor=actor, person=applicant, request=request)


def _put_photo_on_person(*, app: Any, actor: Any, request: Any = None) -> None:
    """The applicant's photo becomes the person's own photo document (X6.1 audit).

    The licence PDF prints the **person's** photo (``person.services.photo_data_uri``), but a
    licence application carries the photo as an *application* document. Without this copy the
    permit and the driving licence would carry no photo at all.
    """
    from apps.person import services as person_services

    applicant = app.applicant_person
    if applicant is None:
        return
    person_services.copy_photo_from_application(
        actor=actor, person=applicant, application=app, request=request
    )


@transaction.atomic
def _issue_driving_licence(app: Any, actor: Any, request: Any = None) -> bool:
    """The second issue: the DRIVING licence, held by the applicant.

    The issue, the close of the learner permit and the link to the driver profile are **one**
    transaction: if the permit cannot be closed, the driving licence must not stay behind as a
    second live document (the applicant would hold two live driving documents and the city
    would lose track of which one is the real one — X6.3 audit).
    """
    from apps.licensing import services as licensing_services

    if driving_licence_of(app) is not None:
        return True  # idempotent: a repeat of the stage does nothing
    _assert_fee_stands(app, LICENCE_FEE)
    # the photo first: the licence PDF is rendered after the transaction commits, and it prints
    # the person's photo (X6.1 audit)
    _put_photo_on_person(app=app, actor=actor, request=request)
    licence = licensing_services.issue(
        actor=actor,
        kind=DRIVING_KIND,
        holder_person=app.applicant_person,
        source_application=app,
        request=request,
    )
    close_permit(actor=actor, app=app, request=request)
    _link_driver_profile(app=app, actor=actor, request=request)
    from . import notifications

    notifications.emit_licence_issued(application=app, licence=licence, actor=actor)
    return True


def on_issue_stage(app: Any, step: Any, actor: Any) -> bool:
    """The ``ISSUE_LICENCE`` stage of the driving chain: the permit first, the driving licence
    last. Which one this is follows from what the application already holds."""
    if permit_of(app) is None:
        return _issue_permit(app, actor)
    return _issue_driving_licence(app, actor)
