"""QA stack only (X18 B-006): let the chair and the members of a committee decide the rounds that
the demo data leaves open (a rejection, which has no visit gate), through the normal services, so the browser specs that make their own
committee (licensing, manufacturer) find none active with open work. Run with ``manage.py shell``."""

import os

assert os.environ.get("QA_STACK") == "1", "QA stack only"

from apps.licensing import committees  # noqa: E402
from apps.licensing.enums import CommitteeRole, VoteChoice  # noqa: E402
from apps.licensing.models import CommitteeMembership, CommitteeRound  # noqa: E402

NOTE = "QA: closed by a rejection so the browser specs find no open round"
done = 0
for _ in range(10):  # a decided round can open the next stage's round
    rounds = list(CommitteeRound.objects.filter(status="OPEN", committee__isnull=False))
    if not rounds:
        break
    for rnd in rounds:
        seats = CommitteeMembership.objects.filter(committee=rnd.committee, to_at__isnull=True)
        for seat in seats.select_related("user"):
            committees.vote(
                actor=seat.user, round=rnd, choice=VoteChoice.REJECT, remarks=NOTE
            )
        chair = seats.get(role=CommitteeRole.CHAIR).user
        committees.decide(actor=chair, round=rnd, decision=VoteChoice.REJECT, remarks=NOTE)
        done += 1
left = CommitteeRound.objects.filter(status="OPEN").count()
print(f"qa_close_rounds: {done} round(s) decided; open now: {left}")
