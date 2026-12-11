"""What the assistant gives back, and the interface a reply engine implements (X10.5, ADR-X102,
X14)."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

CITIZEN, OFFICER, ANONYMOUS = "citizen", "officer", "anonymous"


@dataclass
class Reply:
    text: str
    quick_replies: list[str] = field(default_factory=list)
    links: list[dict[str, str]] = field(default_factory=list)
    intent: str = "fallback"  # bank:<id>, task:<name>, greeting, thanks, signin, refused, fallback
    confidence: int = 0  # 0..100
    matched_id: str = ""  # the bank entry that answered (empty for a task or a fallback)
    lang: str = "bn"
    audience: str = ANONYMOUS

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# a data intent: (user, lang, message) -> Reply. It checks the user's rights itself.
Tool = Callable[[Any, str, str], Reply]
Tools = Mapping[str, Tool]


class Engine(ABC):
    """A reply engine: given a message, the user (``None`` when not signed in), the language the
    user chose (or ``None``), a free ``context`` dict and the ``tools`` it may call, return a
    ``Reply``. Each engine serves one audience (X14): the tools it is given are the only way to
    data, and they carry the permission and scope checks, so a different engine (a local model,
    X15) behind the officer endpoint cannot read more than the officer may."""

    @abstractmethod
    def answer(
        self,
        message: str,
        user: Any,
        lang: str | None,
        context: dict[str, Any] | None = None,
        tools: Tools | None = None,
    ) -> Reply: ...
