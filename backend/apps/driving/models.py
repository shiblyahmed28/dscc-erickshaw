"""The driving licence module's own tables (X6.2).

X6.1 added no table: the learner permit is a ``licensing.Licence`` and the application is a
``workflow.Application``. X6.2 needs one table of its own — the **exam attempt**.

The marks themselves stay in the X3.3 engine (``licensing.ChecklistRun`` and its answers): the
attempt row is the thin, queryable record of *the attempt* — which number it was, when it was, who
took it and how it ended. The rules (the retake wait, the cap, an absent counting) all read this
table.
"""

from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel

from .enums import ExamOutcome


class DrivingExamAttempt(BaseModel):
    """One attempt at the driving exam.

    A pass or a fail carries the signed score sheet (``run``); an absence carries the appointment
    the applicant did not come to (``appointment``). The attempt number is unique per application:
    the rules count the attempts, and the applicant cannot have two of the same number.
    """

    application = models.ForeignKey(
        "workflow.Application", on_delete=models.PROTECT, related_name="exam_attempts"
    )
    appointment = models.ForeignKey(
        "licensing.Appointment", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    run = models.ForeignKey(
        "licensing.ChecklistRun", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    attempt_no = models.PositiveSmallIntegerField()
    outcome = models.CharField(max_length=6, choices=ExamOutcome.choices)
    exam_date = models.DateField()
    examiner = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    signed_at = models.DateTimeField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)  # the parts and the pass mark applied

    class Meta:
        db_table = "driving_exam_attempt"
        ordering = ["-attempt_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "attempt_no"], name="driving_attempt_number_unique"
            ),
            models.CheckConstraint(
                condition=Q(attempt_no__gte=1), name="driving_attempt_number_positive"
            ),
        ]
