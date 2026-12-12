"""The verification engine (X13.1): what a tap or a read of a tag proves.

``verify_nfc`` takes the URL an NTAG 424 DNA mirrors on a tap; ``verify_uhf`` takes the read of a
UCODE
DNA tag (and its TAM1 answer when the reader could get one). Both return a ``TagCheck``: is the tag
authentic, is its counter fresh, is its tamper loop closed, what is it bound to and does that match
what the caller expected. **Every check is recorded** as an append-only ``TagEvent``: who, where,
when, what was read, the result and the reason.

Rules (X13 §0.2 to §0.4):

* A wrong MAC, or a counter that went **backwards**, is a cloned or fake tag: the alarm is raised
  and,
  with the setting ``TAG_CLONE_ACTION=BLOCK`` (the default), the tag is blocked. The **same counter
  again** is a replay (a reloaded page, a copied link): refused and recorded, not blocked. A counter
  that jumped by more than ``TAG_COUNTER_MAX_JUMP`` passes but is flagged.
* An open tamper loop fails the check (``TAG_TAMPER_POLICY=FAIL``) or is flagged (``WARN``).
* A UHF read **without** TAM1 identifies a tag and never clears a mismatch (outcome ``IDENTIFIED``).
* Logs name a tag by its UID only: never a key, a decrypted block or a MAC beyond its first 4 bytes.
* An officer sees the reason of a failure. A citizen never does: ``TagCheck.public_view()`` is only
  pass or not.
"""

import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from apps.core import events, settings_store
from apps.core.exceptions import BusinessRuleError

from . import crypto, keys, services
from .enums import (
    NFC_KINDS,
    UHF_KINDS,
    BoundType,
    EventType,
    Flag,
    Match,
    Outcome,
    Reason,
    Source,
    TagKind,
    TagStatus,
    TamperState,
)
from .models import Tag, TagEvent

logger = logging.getLogger(__name__)

_PATH_KIND = {"chassis": TagKind.CHASSIS_CHIP, "plate": TagKind.PLATE_NFC}
_PATH = re.compile(r"^/t/(chassis|plate)/?\Z")
_QUERY = re.compile(
    r"^k=([A-Za-z0-9_-]{1,40})&p=([0-9A-Fa-f]{32})(?:&s=([A-Za-z]{2}))?&m=([0-9A-Fa-f]{16})\Z"
)


@dataclass(frozen=True)
class Context:
    """What the caller expects the tag to be bound to. Give what you know: the chassis of the
    application being inspected, the plate or the vehicle body of a roadside check."""

    chassis_id: UUID | None = None
    plate_id: UUID | None = None
    body_id: UUID | None = None

    def expected(self, bound_type: str) -> UUID | None:
        wanted: dict[str, UUID | None] = {
            BoundType.CHASSIS: self.chassis_id,
            BoundType.PLATE: self.plate_id,
            BoundType.BODY: self.body_id,
        }
        return wanted.get(bound_type)

    def given(self) -> bool:
        return any((self.chassis_id, self.plate_id, self.body_id))

    def as_data(self) -> dict[str, str]:
        pairs = (("chassis", self.chassis_id), ("plate", self.plate_id), ("body", self.body_id))
        return {name: str(value) for name, value in pairs if value}


@dataclass
class TagCheck:
    outcome: str
    reason: str = ""
    kind: str = ""
    uid: str = ""
    tag: Tag | None = None
    authentic: bool = False
    counter: int | None = None
    counter_ok: bool = False
    tamper: str = TamperState.UNKNOWN
    match: str = Match.NOT_CHECKED
    flags: list[str] = field(default_factory=list)
    blocked: bool = False  # this check blocked the tag
    event: TagEvent | None = None

    @property
    def ok(self) -> bool:
        return self.outcome == Outcome.PASS

    def public_view(self) -> dict[str, bool]:
        """All a citizen gets: it passed or it did not. Never the reason (X13 §0.4)."""
        return {"ok": self.ok}

    def officer_view(self) -> dict[str, Any]:
        tag = self.tag
        return {
            "outcome": self.outcome,
            "ok": self.ok,
            "reason": self.reason,
            "kind": self.kind or (tag.kind if tag else ""),
            "uid": self.uid,
            "tag_id": str(tag.pk) if tag else None,
            "tag_status": tag.status if tag else None,
            "authentic": self.authentic,
            "counter": self.counter,
            "counter_ok": self.counter_ok,
            "tamper": self.tamper,
            "bound_type": tag.bound_type if tag else "",
            "bound_id": str(tag.bound_id) if tag and tag.bound_id else None,
            "match": self.match,
            "flags": list(self.flags),
            "blocked": self.blocked,
            "event_id": str(self.event.pk) if self.event else None,
        }


@dataclass(frozen=True)
class SunParams:
    kind: str
    key_id: str
    picc: bytes
    tamper: str
    mac: bytes
    mac_input: bytes


def parse_url(url: str) -> SunParams | None:
    """Split the URL a tag mirrors:
    ``<host>/t/<chassis|plate>?k=<key id>&p=<PICC>[&s=<TT>]&m=<MAC>``.
    ``mac_input`` is the ASCII from the tamper letters to the MAC value, as the tag was personalised
    to MAC it (empty when the tag has no tamper letters)."""
    text = str(url or "").strip()
    head, _, query = text.partition("?")
    path = "/" + head.split("//", 1)[-1].partition("/")[2]
    path_match = _PATH.match(path)
    query_match = _QUERY.match(query)
    if not path_match or not query_match or len(text) > 400:
        return None
    key_id, picc, tamper, mac = query_match.groups()
    mac_input = b""
    if tamper:
        mac_input = query[query_match.start(3) : query_match.start(4)].encode("ascii")
    return SunParams(
        kind=_PATH_KIND[path_match.group(1)],
        key_id=key_id,
        picc=bytes.fromhex(picc),
        tamper=(tamper or "").upper(),
        mac=bytes.fromhex(mac),
        mac_input=mac_input,
    )


def _tamper_of(letters: str) -> str:
    """NTAG 424 DNA TagTamper mirrors two letters, permanent then current, each ``C`` (closed),
    ``O`` (open) or ``I`` (not measured). Either one open means the loop was cut."""
    if not letters:
        return TamperState.UNKNOWN
    if "O" in letters:
        return TamperState.OPEN
    return TamperState.CLOSED if letters == "CC" else TamperState.UNKNOWN


# ------------------------------------------------------------------ recording


def _record(
    check: TagCheck,
    *,
    source: str,
    actor: Any,
    place: str,
    context: Context,
    data: dict[str, Any] | None = None,
) -> TagCheck:
    check.event = services.record_event(
        tag=check.tag,
        uid=check.uid,
        type=EventType.VERIFY_OK if check.outcome != Outcome.FAIL else EventType.VERIFY_FAIL,
        actor=actor,
        source=source,
        place=place[:120],
        reason=check.reason,
        authentic=check.authentic if check.reason != Reason.MALFORMED else None,
        counter=check.counter,
        tamper=check.tamper,
        flags=list(check.flags),
        context=context.as_data(),
        data={"outcome": check.outcome, "match": check.match, **(data or {})},
    )
    logger.info(
        "tag check uid=%s kind=%s source=%s outcome=%s reason=%s",
        check.uid or "-",
        check.kind or "-",
        source,
        check.outcome,
        check.reason or "-",
    )
    return check


def _alarm(tag: Tag, check: TagCheck, *, actor: Any, may_block: bool = True) -> None:
    """A cloned or fake tag: tell whoever is configured to know and, by setting, block the tag.
    ``may_block=False`` is for a read that needs no secret to forge (a UHF answer): it raises
    the alarm and never blocks, so a garbled read or a stranger who knows a TID cannot block a
    genuine plate."""
    if may_block and settings_store.get_value("TAG_CLONE_ACTION") == "BLOCK":
        services.block(actor=actor, tag=tag, reason=check.reason, automatic=True)
        tag.refresh_from_db()
        check.blocked = True
    events.emit(
        "tag.clone_suspected",
        payload={
            "uid": tag.uid,
            "kind": tag.kind,
            "reason": check.reason,
            "blocked": check.blocked,
            "alert_roles": settings_store.get_value("TAG_ALERT_ROLES"),
        },
        actor=actor,
    )


def _match(tag: Tag, context: Context) -> tuple[str, bool]:
    """(the result against what the caller expects, whether it is an agreement or not given)."""
    if not context.given():
        return Match.NOT_CHECKED, True
    if not tag.bound_type or tag.bound_id is None:
        return Match.UNBOUND, False
    wanted = context.expected(tag.bound_type)
    if wanted is None:
        # the caller named other objects only: this tag proves nothing about them (fail closed)
        return Match.MISMATCH, False
    return (Match.MATCH, True) if wanted == tag.bound_id else (Match.MISMATCH, False)


def _status_reason(tag: Tag) -> str:
    return {
        TagStatus.BLOCKED: Reason.TAG_BLOCKED,
        TagStatus.RETIRED: Reason.TAG_RETIRED,
        TagStatus.BLANK: Reason.NOT_PERSONALISED,
    }.get(TagStatus(tag.status), "")


def _unusable(tag: Tag) -> str:
    """Why a simulated tag cannot be trusted here, or empty."""
    if tag.batch.simulated and not keys.simulator_enabled():
        return Reason.SIMULATED_REFUSED
    return ""


# ------------------------------------------------------------------ NFC


def verify_nfc(
    url: str, *, context: Context | None = None, actor: Any = None, place: str = ""
) -> TagCheck:
    """Check the URL of a tap of an NTAG 424 DNA (chassis chip or plate NFC)."""
    context = context or Context()
    kwargs = {"source": Source.NFC, "actor": actor, "place": place, "context": context}
    params = parse_url(url)
    with transaction.atomic():
        if params is None:
            return _record(TagCheck(Outcome.FAIL, Reason.MALFORMED), **kwargs)
        base = TagCheck(Outcome.FAIL, kind=params.kind)
        try:
            keyset = keys.get_store().keyset(params.key_id)
        except keys.TagKeyError as exc:
            base.reason = (
                Reason.KEYS_NOT_CONFIGURED
                if exc.code == "KEYS_NOT_CONFIGURED"
                else Reason.UNKNOWN_KEY
            )
            return _record(base, **kwargs, data={"key_id": params.key_id})
        try:
            picc = crypto.decrypt_picc(keyset.meta, params.picc)
        except crypto.TagCryptoError:
            base.reason = Reason.BAD_PICC
            return _record(base, **kwargs, data={"key_id": params.key_id})
        base.uid = picc.uid.hex().upper()
        base.counter = picc.counter
        tag = (
            Tag.objects.select_for_update(of=("self",))
            .select_related("batch")
            .filter(uid=base.uid)
            .first()
        )
        if tag is None:
            base.reason = Reason.UNKNOWN_TAG
            return _record(base, **kwargs)
        base.tag = tag
        return _check_known_nfc(base, tag, params, keyset, picc, **kwargs)


def _check_known_nfc(
    check: TagCheck,
    tag: Tag,
    params: SunParams,
    keyset: keys.KeySet,
    picc: crypto.PiccData,
    **kwargs: Any,
) -> TagCheck:
    actor, context = kwargs["actor"], kwargs["context"]
    if tag.kind != params.kind or TagKind(tag.kind) not in NFC_KINDS:
        check.reason = Reason.KIND_MISMATCH
        return _record(check, **kwargs)
    if reason := _unusable(tag):
        check.reason = reason
        return _record(check, **kwargs)
    # 1. is it the chip? the MAC under the tag's own diversified key
    file_key = crypto.diversify(keyset.file, picc.uid, system_id=crypto.SYSTEM_IDS[tag.kind])
    expected = crypto.sdm_mac(file_key, picc.uid, picc.counter, params.mac_input)
    if not crypto.same(expected, params.mac):
        check.reason = Reason.BAD_CMAC
        _alarm(tag, check, actor=actor)
        return _record(check, **kwargs, data={"mac4": params.mac[:4].hex()})
    check.authentic = True
    # 2. is it a fresh tap? the counter only goes up
    last = tag.last_counter
    if last is not None and picc.counter == last:
        check.reason = Reason.REPLAY
        return _record(check, **kwargs)
    if last is not None and picc.counter < last:
        check.reason = Reason.COUNTER_BACKWARDS
        _alarm(tag, check, actor=actor)
        return _record(check, **kwargs, data={"last_counter": last})
    check.counter_ok = True
    jump = picc.counter - (last if last is not None else picc.counter)
    if jump > int(settings_store.get_value("TAG_COUNTER_MAX_JUMP")):
        check.flags.append(Flag.COUNTER_JUMP)
    tag.last_counter = picc.counter
    # 3. the tamper loop (the letters are inside the MAC, so they are trusted only now)
    check.tamper = _tamper_of(params.tamper)
    if check.tamper != TamperState.UNKNOWN:
        tag.tamper_state = check.tamper
    tag.last_seen_at = timezone.now()
    tag.save(update_fields=["last_counter", "tamper_state", "last_seen_at", "updated_at"])
    failed = ""
    if check.tamper == TamperState.OPEN:
        services.record_event(
            tag=tag,
            type=EventType.TAMPER_OPEN,
            actor=actor,
            source=Source.NFC,
            place=kwargs["place"],
        )
        events.emit(
            "tag.tamper_open",
            payload={
                "uid": tag.uid,
                "kind": tag.kind,
                "reason": Reason.TAMPER_OPEN,
                "alert_roles": settings_store.get_value("TAG_ALERT_ROLES"),
            },
            actor=actor,
        )
        if settings_store.get_value("TAG_TAMPER_POLICY") == "FAIL":
            failed = Reason.TAMPER_OPEN
        else:
            check.flags.append(Flag.TAMPER_OPEN)
    # 4. may it be used, and is it the thing we expect?
    failed = failed or _status_reason(tag)
    check.match, agrees = _match(tag, context)
    if not failed and not agrees:
        failed = Reason.NOT_BOUND if check.match == Match.UNBOUND else Reason.CONTEXT_MISMATCH
    if failed:
        check.reason = failed
        return _record(check, **kwargs)
    check.outcome = Outcome.PASS
    return _record(check, **kwargs)


# ------------------------------------------------------------------ UHF


@dataclass(frozen=True)
class UhfRead:
    """One read of a UCODE DNA tag by a reader. ``challenge`` and ``response`` are the TAM1
    exchange;
    a reader that cannot do it sends neither and the read only identifies the tag."""

    tid: str = ""
    epc: str = ""
    challenge: bytes | None = None
    response: bytes | None = None
    reader: str = ""
    at: datetime | None = None


def verify_uhf(
    read: UhfRead, *, context: Context | None = None, actor: Any = None, place: str = ""
) -> TagCheck:
    context = context or Context()
    kwargs = {
        "source": Source.UHF,
        "actor": actor,
        "place": place or read.reader,
        "context": context,
    }
    with transaction.atomic():
        tid = ""
        if read.tid:
            try:
                tid = services.normalise_uid(TagKind.PLATE_UHF, read.tid)
            except BusinessRuleError:  # a malformed TID is a malformed read
                return _record(TagCheck(Outcome.FAIL, Reason.MALFORMED), **kwargs)
        lookup = Tag.objects.select_for_update(of=("self",)).select_related("batch")
        by_tid = lookup.filter(uid=tid).first() if tid else None
        # the EPC can be rewritten: it names a tag but never proves one
        tag = by_tid or (lookup.filter(epc=read.epc.upper()).first() if read.epc else None)
        check = TagCheck(Outcome.FAIL, uid=(tid or read.epc.upper())[:48], tag=tag)  # TagEvent.uid
        if tag is None:
            check.reason = Reason.UNKNOWN_TAG
            return _record(check, **kwargs)
        check.uid, check.kind = tag.uid, tag.kind
        if tid and by_tid is None:
            # the EPC names a real tag but the chip under it has another TID: an EPC copied onto
            # a blank chip
            check.reason = Reason.TID_MISMATCH
            _alarm(tag, check, actor=actor, may_block=False)
            return _record(check, **kwargs)
        if TagKind(tag.kind) not in UHF_KINDS:
            check.reason = Reason.KIND_MISMATCH
            return _record(check, **kwargs)
        if reason := _unusable(tag):
            check.reason = reason
            return _record(check, **kwargs)
        authenticated = False
        if by_tid is not None and read.challenge and read.response:
            try:
                keyset = keys.get_store().keyset(tag.batch.key_id)
            except keys.TagKeyError as exc:
                check.reason = (
                    Reason.KEYS_NOT_CONFIGURED
                    if exc.code == "KEYS_NOT_CONFIGURED"
                    else Reason.UNKNOWN_KEY
                )
                return _record(check, **kwargs)
            if keyset.uhf is None:
                check.reason = Reason.UNKNOWN_KEY
                return _record(check, **kwargs)
            tid_bytes = bytes.fromhex(tag.uid) if len(tag.uid) == 24 else b""
            key = (
                crypto.diversify(keyset.uhf, tid_bytes, system_id=crypto.SYSTEM_IDS[tag.kind])
                if tid_bytes
                else b""
            )
            if not key or not crypto.tam1_valid(key, read.challenge, tid_bytes, read.response):
                check.reason = Reason.BAD_TAM
                _alarm(tag, check, actor=actor, may_block=False)
                return _record(check, **kwargs, data={"answer4": read.response[:4].hex()})
            seen = hashlib.sha256(read.challenge).hexdigest()[:32]
            if tag.last_challenge == seen:
                check.authentic = True
                check.reason = Reason.REPLAY
                return _record(check, **kwargs)
            tag.last_challenge = seen
            authenticated = check.authentic = True
        tag.last_seen_at = timezone.now()
        tag.save(update_fields=["last_challenge", "last_seen_at", "updated_at"])
        failed = _status_reason(tag)
        check.match, agrees = _match(tag, context)
        if not failed and not agrees:
            failed = Reason.NOT_BOUND if check.match == Match.UNBOUND else Reason.CONTEXT_MISMATCH
        if failed:
            check.reason = failed  # a hit needs no proof: a blocked or mismatched tag is a hit
            return _record(check, **kwargs)
        if not authenticated:
            check.outcome = Outcome.IDENTIFIED
            check.reason = Reason.UNAUTHENTICATED
            return _record(check, **kwargs)
        check.outcome = Outcome.PASS
        return _record(check, **kwargs)
