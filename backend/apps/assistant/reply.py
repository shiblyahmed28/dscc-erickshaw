"""What the assistant gives back, and the interface a reply engine implements (X10.5, ADR-X102)."""

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any

CITIZEN, OFFICER, ANONYMOUS = "citizen", "officer", "anonymous"


@dataclass
class Reply:
    text: str
    quick_replies: list[str] = field(default_factory=list)
    links: list[dict[str, str]] = field(default_factory=list)
    intent: str = "fallback"  # bank:<id>, task:<name>, greeting, thanks, signin, fallback
    confidence: int = 0  # 0..100
    matched_id: str = ""  # the bank entry that answered (empty for a task or a fallback)
    lang: str = "bn"
    audience: str = ANONYMOUS

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class Engine(ABC):
    """A reply engine: given a message, the user (``None`` when not signed in), the language the
    user chose (or ``None``) and a free ``context`` dict, return a ``Reply``. The rule engine is
    the default; a local model could be plugged in behind the same interface later (X10.8), with
    the same permission and scope rules, which are checked by the data intents, not by the engine
    a deployment chooses."""

    @abstractmethod
    def answer(
        self, message: str, user: Any, lang: str | None, context: dict[str, Any] | None
    ) -> Reply: ...
