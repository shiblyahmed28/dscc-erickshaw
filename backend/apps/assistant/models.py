import uuid

from django.db import models


class AssistantLog(models.Model):
    """One line per question (X10.5): what kind of user asked, in which language, which intent
    answered and how sure it was. The text of the question is kept **only** for a question the
    assistant could not answer (the administrators improve the bank from them) and never when it
    holds a run of ten or more digits (a NID or a phone number) or an e-mail address. No user is
    stored. Append-only: rows are never changed (``services.log``), and nothing here is business
    data, so there is no audit row per question."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    audience = models.CharField(max_length=10)  # citizen | officer | anonymous
    lang = models.CharField(max_length=2)
    intent = models.CharField(
        max_length=60
    )  # bank:<id>, task:<name>, greeting, thanks, signin, fallback
    matched_id = models.CharField(max_length=40, blank=True)
    confidence = models.PositiveSmallIntegerField(default=0)
    answered = models.BooleanField(default=True)
    text = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["answered", "-created_at"], name="assistant_log_unanswered")
        ]

    def __str__(self) -> str:
        return f"{self.intent} {self.confidence}"
