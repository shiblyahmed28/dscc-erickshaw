"""Dev only (X3.4): one synthetic model-approval application put straight into a committee
document round, so that the committee screens can be tried before the manufacturer flow exists
(X5.2) (``make simulate-committee``). Needs PAYMENT_MODE=mock, as the other dev simulators.

The chain is the application's own copy: documents round, then post-visit round. No policy is
changed. The round goes to the active MODEL committee, or waits for one to be formed."""

import secrets
from datetime import date
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.core import pii
from apps.licensing.models import CommitteeRound
from apps.person import services as person_services
from apps.person.models import Person
from apps.workflow import engine, services, transitions
from apps.workflow.enums import (
    ApplicationKind,
    ApplicationState,
    ApplicationType,
    Channel,
    StageKind,
    StageOrganisation,
    StepMode,
)
from apps.workflow.models import Application, ApplicationStep

STAGES = (
    ("COMMITTEE_DOCUMENTS", "কমিটির নথি পর্যালোচনা", "Committee document review", ""),
    (
        "COMMITTEE_POST_VISIT",
        "পরিদর্শনের পর কমিটির সিদ্ধান্ত",
        "Committee decision after the visit",
        ApplicationState.AWAITING_ISSUE,
    ),
)


def _nid() -> str:
    while True:
        nid = "999" + str(secrets.randbelow(10**7)).zfill(7)
        if not Person.objects.filter(nid_hash=pii.nid_hash(nid)).exists():
            return nid


class Command(BaseCommand):
    help = "Dev only: a synthetic application in a committee document round."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG or settings.PAYMENT_MODE != "mock":
            raise CommandError("a development tool: it needs DEBUG=true and PAYMENT_MODE=mock")
        with transaction.atomic():
            person = person_services.create_person(
                actor=None,
                name_bn="রফিকুল ইসলাম",
                name_en="RAFIQUL ISLAM",
                father_name="আব্দুল করিম",
                mother_name="আমেনা বেগম",
                date_of_birth=date(1985, 3, 12),
                gender="MALE",
                nid=_nid(),
                mobile="01712345678",
                present_address="১২ ধোলাইখাল রোড, ঢাকা",
                permanent_address="১২ ধোলাইখাল রোড, ঢাকা",
            )
            app = Application(
                application_no=services.number_for(ApplicationKind.MODEL_APPROVAL),
                type=ApplicationType.MODEL_APPROVAL,
                kind=ApplicationKind.MODEL_APPROVAL,
                channel=Channel.COUNTER,
                state=ApplicationState.SUBMITTED,
                submitted_at=timezone.now(),
                applicant_person=person,
                form_data={"schema_version": 1, "licence": {"kind": "MODEL"}, "sections": {}},
            )
            app.save()
            for number, (code, bn, en, done) in enumerate(STAGES, start=1):
                ApplicationStep.objects.create(
                    application=app,
                    step_no=number,
                    name_bn=bn,
                    name_en=en,
                    mode=StepMode.ANY_ONE,
                    code=code,
                    stage_kind=StageKind.COMMITTEE,
                    organisation_kind=StageOrganisation.COMMITTEE,
                    done_state=done,
                    is_final=number == len(STAGES),
                )
            transitions.set_state(app, ApplicationState.SUBMITTED, actor=None)
            engine.activate_next_steps(app=app, actor=None)
        round_ = CommitteeRound.objects.select_related("committee").get(application=app)
        self.stdout.write(f"application {app.application_no}: committee round {round_.number} open")
        self.stdout.write(
            f"committee: {round_.committee.name_en}"
            if round_.committee
            else "no active MODEL committee yet: form one under Administration → Committees"
        )
