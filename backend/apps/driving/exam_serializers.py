"""The shapes of the driving exam's API (X6.2): the examiner's screen, the booking and the
result."""

from rest_framework import serializers as s


class ExamBookInput(s.Serializer):
    """Booking the exam at an exam-centre slot. The slot carries the place and the time; the
    engine takes it under a row lock, so two officers cannot both take the last place."""

    slot = s.UUIDField()
    officer_ids = s.ListField(child=s.UUIDField(), required=False, default=list)
    note = s.CharField(max_length=300, required=False, allow_blank=True)


class ExamCancelInput(s.Serializer):
    """Cancelling a booked exam; the slot's place is given back."""

    reason = s.CharField(max_length=300)


class ExamAttemptInput(s.Serializer):
    """Recording the result of an exam: the signed score sheet (``run``) of the appointment.

    The marks themselves are written through the X3.3 checklist endpoints; this records the
    attempt. The day may be given when the examiner records it later than the day of the exam.
    """

    run = s.UUIDField()
    exam_date = s.DateField(required=False, allow_null=True)


class ExamAbsenceInput(s.Serializer):
    """Recording that the applicant did not come to the exam."""

    appointment = s.UUIDField()
    exam_date = s.DateField(required=False, allow_null=True)


class ExamSummarySerializer(s.Serializer):
    """What the examiner's screen shows about the exam: the attempts, the rules in force and
    the booking."""

    application_id = s.CharField()
    state = s.CharField()
    permit_valid = s.BooleanField()
    attempts_made = s.IntegerField()
    max_attempts = s.IntegerField()
    attempts_left = s.IntegerField()
    retake_wait_days = s.IntegerField()
    retake_available_on = s.CharField(allow_blank=True)
    can_attempt = s.BooleanField()
    sheet_waiting = s.BooleanField()
    pass_percent = s.IntegerField()
    missed_counts_as_attempt = s.BooleanField()
    appointment = s.DictField()
    attempts = s.ListField(child=s.DictField())
    last_outcome = s.CharField(allow_blank=True)
