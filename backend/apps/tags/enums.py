"""Enums of the tag registry (X13.1). Values are UPPER_SNAKE; Bangla labels live in the locale."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class TagKind(models.TextChoices):
    CHASSIS_CHIP = "CHASSIS_CHIP", _("Chassis chip (NFC)")
    PLATE_NFC = "PLATE_NFC", _("Plate NFC")
    PLATE_UHF = "PLATE_UHF", _("Plate UHF RFID")
    BODY_UHF = "BODY_UHF", _("Body sticker UHF RFID")


# NTAG 424 DNA TagTamper (a phone taps it) and UCODE DNA (a UHF reader reads it)
NFC_KINDS = frozenset({TagKind.CHASSIS_CHIP, TagKind.PLATE_NFC})
UHF_KINDS = frozenset({TagKind.PLATE_UHF, TagKind.BODY_UHF})


class BatchStatus(models.TextChoices):
    ORDERED = "ORDERED", _("Ordered")
    ENCODED = "ENCODED", _("Sent to the supplier for encoding")
    RECEIVED = "RECEIVED", _("Received (manifest imported)")
    CLOSED = "CLOSED", _("Closed")


class TagStatus(models.TextChoices):
    BLANK = "BLANK", _("Blank")
    PERSONALISED = "PERSONALISED", _("Personalised")
    ISSUED = "ISSUED", _("Issued")
    INSTALLED = "INSTALLED", _("Installed")
    BOUND = "BOUND", _("Bound")
    BLOCKED = "BLOCKED", _("Blocked")
    RETIRED = "RETIRED", _("Retired")


class TamperState(models.TextChoices):
    CLOSED = "CLOSED", _("Closed")
    OPEN = "OPEN", _("Open")
    UNKNOWN = "UNKNOWN", _("Not reported")


class BoundType(models.TextChoices):
    CHASSIS = "CHASSIS", _("Chassis")
    PLATE = "PLATE", _("Plate")
    BODY = "BODY", _("Vehicle body")


class EventType(models.TextChoices):
    PERSONALISE = "PERSONALISE", _("Personalised (manifest imported)")
    ISSUE = "ISSUE", _("Issued")
    INSTALL = "INSTALL", _("Installed")
    BIND = "BIND", _("Bound")
    VERIFY_OK = "VERIFY_OK", _("Check passed")
    VERIFY_FAIL = "VERIFY_FAIL", _("Check failed")
    TAMPER_OPEN = "TAMPER_OPEN", _("Tamper loop open")
    BLOCK = "BLOCK", _("Blocked")
    UNBLOCK = "UNBLOCK", _("Unblocked")
    RETIRE = "RETIRE", _("Retired")


class Source(models.TextChoices):
    NFC = "NFC", "NFC"
    UHF = "UHF", "UHF"
    ADMIN = "ADMIN", "Admin"


class Outcome(models.TextChoices):
    PASS = "PASS", _("Passed")
    FAIL = "FAIL", _("Failed")
    IDENTIFIED = "IDENTIFIED", _("Identified only (not authenticated)")


class Match(models.TextChoices):
    NOT_CHECKED = "NOT_CHECKED", _("No expectation given")
    MATCH = "MATCH", _("Matches")
    MISMATCH = "MISMATCH", _("Does not match")
    UNBOUND = "UNBOUND", _("Tag is not bound")


class Reason:
    """Why a check failed. Officers see the code and its text; a citizen never sees either (X13
    §0.4). A reason beginning ``CLONE_`` raises the cloned-or-fake-tag alarm."""

    MALFORMED = "MALFORMED"  # the URL or read is not one of ours
    KEYS_NOT_CONFIGURED = "KEYS_NOT_CONFIGURED"
    UNKNOWN_KEY = "UNKNOWN_KEY"
    BAD_PICC = "BAD_PICC"  # the encrypted block does not decrypt to a tag
    UNKNOWN_TAG = "UNKNOWN_TAG"
    KIND_MISMATCH = "KIND_MISMATCH"
    NOT_PERSONALISED = "NOT_PERSONALISED"
    TAG_BLOCKED = "TAG_BLOCKED"
    TAG_RETIRED = "TAG_RETIRED"
    SIMULATED_REFUSED = "SIMULATED_REFUSED"
    BAD_CMAC = "CLONE_BAD_CMAC"
    BAD_TAM = "CLONE_BAD_TAM"  # a UHF tag answered its challenge wrongly
    TID_MISMATCH = "CLONE_TID_MISMATCH"  # a known EPC on a chip with another TID
    REPLAY = "REPLAY"  # the same counter again: a page reload or a copied link (not a clone)
    COUNTER_BACKWARDS = "CLONE_COUNTER_BACKWARDS"
    TAMPER_OPEN = "TAMPER_OPEN"
    CONTEXT_MISMATCH = "CONTEXT_MISMATCH"
    NOT_BOUND = "NOT_BOUND"
    UNAUTHENTICATED = "UNAUTHENTICATED"  # a UHF read without TAM1: identification only


class Flag:
    """Things worth a look that do not fail a check."""

    COUNTER_JUMP = "COUNTER_JUMP"
    TAMPER_OPEN = "TAMPER_OPEN"  # tamper policy WARN


class CloneAction(models.TextChoices):
    BLOCK = "BLOCK", _("Block the tag")
    FLAG = "FLAG", _("Only flag it")


class AllocationStatus(models.TextChoices):
    """A manufacturer's allocation of chassis chips (X13.2): prepared by DSCC, handed over, and
    received (signed for) by the manufacturer. Chips are installed only after it is received."""

    PREPARED = "PREPARED", _("Prepared by DSCC")
    HANDED_OVER = "HANDED_OVER", _("Handed over by DSCC")
    RECEIVED = "RECEIVED", _("Received by the manufacturer")
    CLOSED = "CLOSED", _("Closed")


class ReplacementStatus(models.TextChoices):
    REQUESTED = "REQUESTED", _("Requested")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
