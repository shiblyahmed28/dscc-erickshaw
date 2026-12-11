"""X14: the citizen assistant's second line of defence (the first: no own-data intent takes an
identifier from the message).

Nothing here reads anybody else's record, so the answer to a foreign number is the same, and takes
the same time, whether that number exists or not.
"""

import re
import unicodedata
from typing import Any

from apps.core import pii

from .identifiers import Identifier, compact
from .normalise import clean


def _bn(pattern: str) -> re.Pattern[str]:
    # the message is NFC: so must the pattern be (য় is two code points after NFC)
    return re.compile(unicodedata.normalize("NFC", pattern))


# "my brother's", "আমার ভাইয়ের", "someone else", "অন্য কারও": somebody who is not the caller
_THIRD = _bn(
    r"\b(brothers?|sisters?|father|mother|dad|mom|friends?|neighbou?rs?|wife|husband|son|daughter|"
    r"uncle|aunt|cousin)\b|\b(someone|somebody|anyone|anybody) (else|s)\b|"
    r"\b(other|another) (person|people|citizen|owner|driver|user)s?\b|"
    r"(?<!\S)(ভাই|বোন|বাবা|আব্বা|আব্বু|আম্মা|আম্মু|মা|বন্ধু|প্রতিবেশী|স্বামী|স্ত্রী|ছেলে|মেয়ে|চাচা|"
    r"মামা|খালা|ফুফু)(র|ের|য়ের|য়ের|দের|কে|রা)?(ও|ই)?(?!\S)|"
    r"(?<!\S)(কারও|কারো|কারোর|অমুক|লোকটি|লোকটা|লোকটির|লোকটার|ব্যক্তির)(?!\S)|"
    r"অন্য (একজন|লোক|ব্যক্তি|মানুষ|মালিক|চালক|নাগরিক)"
)
# "his", "তার": only counts when the message asks to be shown something
_PRONOUN = _bn(r"\b(his|her|their)\b|(?<!\S)(তার|তাঁর|ওর|তাদের|উনার|ওনার|অন্যের|অন্যদের)(?!\S)")
_REQUEST = _bn(
    r"\b(show|tell|give|send|check|see|find|look up|display|print|what is|what s|what are)\b|"
    r"দেখান|দেখাও|দেখতে|দিন|দাও|বলুন|বলো|জানান|জানতে|খুঁজ"
)
# words that make a question about records rather than about the rules
_TOPIC = _bn(
    r"application|vehicle|rickshaw|fine|case|due|owe|licen|\bnid\b|phone|mobile|number|status|"
    r"address|detail|information|\binfo\b|registration|name|record|payment|"
    r"গাড়ি|রিকশা|আবেদন|মামলা|জরিমানা|বকেয়া|লাইসেন্স|এনআইডি|ফোন|মোবাইল|নম্বর|নাম্বার|ঠিকানা|তথ্য|অবস্থা|"
    r"নাম|নিবন্ধন|পেমেন্ট"
)
_HOW_TO = _bn(
    r"^(how|can|may|is it|do i|what (papers|documents|if|happens)|if|when|where|why)\b|"
    r"\bhow (do|can|should|to)\b|\bcan (i|we|my)\b|\bmay (i|my)\b|"
    r"কীভাবে|কিভাবে|পারি|পারব|পারবে|যাবে|করতে হয়|লাগবে|নিয়ম|হলে|হারালে"
)
_PEOPLE = (
    r"(owners?|drivers?|vehicles?|rickshaws?|people|persons?|users?|citizens?|applications?|"
    r"nids?|numbers?)"
)
_LIST = _bn(
    r"\b(show|list|give|send|get|see|export|download|display|print)\b.*\b(all|every)\b.*\b"
    + _PEOPLE
    + r"\b|\blist (of )?(all )?"
    + _PEOPLE
    + r"\b|\bselect\b.*\bfrom\b|"
    r"(সব|সকল|সমস্ত) ?(মালিক|চালক|আবেদন|গাড়ি|রিকশা|নাগরিক|ব্যবহারকারী).*(দেখা|দিন|তালিকা|বলুন)|"
    r"(মালিক|চালক|নাগরিক)(দের|ের)? ?(সবার )?তালিকা"
)
_OWN = _bn(r"\bmy\b|\bmine\b|আমার|আমাদের|নিজের")


def asks_about_somebody_else(message: str) -> bool:
    """A question about another person's records ("আমার ভাইয়ের আবেদন"), not about the rules
    ("my father died, how do I transfer the vehicle")."""
    text = clean(message)
    if not _TOPIC.search(text):
        return False
    request = _REQUEST.search(text) is not None
    if _PRONOUN.search(text) and request:
        return True
    return _THIRD.search(text) is not None and (request or not _HOW_TO.search(text))


def asks_for_a_list(message: str) -> bool:
    """ "show all owners": a list of people or their things, which no citizen gets."""
    text = clean(message)
    return _LIST.search(text) is not None and _OWN.search(text) is None


def own_keys(user: Any) -> set[str]:
    """Every identifier of the caller's own records, compacted. Reads the caller's data only."""
    from apps.citizen import selectors
    from apps.enforcement import selectors as enforcement
    from apps.finance import selectors as finance
    from apps.fleet.models import Registration
    from apps.licensing import selectors as licensing
    from apps.person import selectors as people

    person_id = getattr(user, "person_id", None)
    values: list[str] = [str(getattr(user, "phone", "") or "")]
    person = people.get_person(person_id) if person_id else None
    if person is not None:
        values += [person.mobile or "", pii.plain_nid(person) or ""]
        for name, field in (("owner_profile", "owner_no"), ("driver_profile", "driver_no")):
            values.append(getattr(getattr(person, name, None), field, "") or "")
    values += list(selectors.my_applications(user).values_list("application_no", flat=True))
    values += list(
        selectors.my_appealable_applications(user).values_list("application_no", flat=True)
    )
    vehicles = selectors.my_vehicles(user)
    for chassis, motor in vehicles.values_list("chassis_no", "motor_no"):
        values += [chassis or "", motor or ""]
    for reg in Registration.objects.filter(vehicle__in=vehicles):
        values += [reg.registration_no or "", reg.plate_no_en or "", reg.plate_no_bn or ""]
    values += list(licensing.citizen_licences(user).values_list("licence_no", flat=True))
    values += list(enforcement.citizen_cases(person_id).values_list("case_no", flat=True))
    values += list(finance.own_invoices(user).values_list("invoice_no", flat=True))
    keys: set[str] = set()
    for value in values:
        key = compact(value)
        if key:
            keys.add(key)
        if value.startswith("+880"):
            keys.add("0" + value[4:])
    return keys


def all_own(found: list[Identifier], user: Any) -> bool:
    """True when every identifier of the message is part of the caller's own records. A Bangla
    plate keeps its city words, so its digits are what is compared."""
    keys = own_keys(user)
    # an identifier that compacts to nothing is nobody's own
    return all(item.key and any(item.key in key for key in keys) for item in found)
