"""The administrators' report of questions the assistant could not answer (X10.5)."""

from collections import Counter
from typing import Any

from django.db.models import Count, QuerySet

from .models import AssistantLog


def unanswered() -> QuerySet[AssistantLog]:
    return AssistantLog.objects.filter(answered=False)


def report(limit: int = 100) -> dict[str, Any]:
    """The most frequent unanswered questions (same text counted together) and the totals."""
    rows = unanswered().exclude(text="").values_list("text", "lang")
    counts: Counter[tuple[str, str]] = Counter((t.strip().lower(), lang) for t, lang in rows)
    total = AssistantLog.objects.count()
    missed = unanswered().count()
    by_intent = {
        r["intent"]: r["n"]
        for r in AssistantLog.objects.values("intent").annotate(n=Count("id")).order_by("-n")[:20]
    }
    return {
        "total": total,
        "unanswered": missed,
        "answered_percent": round(100 * (total - missed) / total, 1) if total else None,
        "questions": [
            {"text": text, "lang": lang, "count": n}
            for (text, lang), n in counts.most_common(limit)
        ],
        "by_intent": by_intent,
    }
