"""Bilingual messages for the error envelope (API.md §1): code -> (bn, en)."""

from .i18n import bn_digits

MESSAGES: dict[str, tuple[str, str]] = {
    "validation": ("প্রদত্ত তথ্য সঠিক নয়।", "The submitted data is invalid."),
    "not_authenticated": ("অনুগ্রহ করে লগইন করুন।", "Authentication is required."),
    "authentication_failed": ("লগইন তথ্য সঠিক নয়।", "Authentication failed."),
    "permission_denied": ("এই কাজের অনুমতি আপনার নেই।", "You do not have permission to do this."),
    "account_not_provisioned": (
        "আপনার অ্যাকাউন্টটি এই সিস্টেমে চালু করা হয়নি। প্রশাসকের সাথে যোগাযোগ করুন।",
        "Your account has not been set up in this system. Contact an administrator.",
    ),
    "account_disabled": (
        "আপনার অ্যাকাউন্টটি বন্ধ আছে। প্রশাসকের সাথে যোগাযোগ করুন।",
        "Your account is disabled. Contact an administrator.",
    ),
    "account_type_mismatch": (
        "এই অ্যাকাউন্ট দিয়ে এই পোর্টালে প্রবেশ করা যাবে না।",
        "This account cannot be used for this portal.",
    ),
    "service_unavailable": (
        "সেবাটি সাময়িকভাবে পাওয়া যাচ্ছে না। কিছুক্ষণ পরে আবার চেষ্টা করুন।",
        "The service is temporarily unavailable. Please try again shortly.",
    ),
    "not_found": ("অনুসন্ধানকৃত তথ্য পাওয়া যায়নি।", "The requested resource was not found."),
    "method_not_allowed": ("এই পদ্ধতি অনুমোদিত নয়।", "Method not allowed."),
    "throttled": (
        "অনেক বেশি অনুরোধ। কিছুক্ষণ পরে চেষ্টা করুন।",
        "Too many requests. Please try again later.",
    ),
    "RULE_NOT_CONFIGURED": (
        "এই নিয়মটি সিস্টেমে নির্ধারণ করা নেই।",
        "The rule {code} is not configured for {on}.",
    ),
    "RULE_UNKNOWN": (
        "এই কোডের কোনো নিয়ম সংজ্ঞায়িত নেই।",
        "There is no rule definition for the code {code}.",
    ),
    "RULE_INVALID": (
        "নিয়মের মান সঠিক নয়।",
        "The value is not valid for the rule {code}.",
    ),
    "RULE_PERIOD_OVERLAP": (
        "এই নিয়মের কার্যকর সময়কাল অন্য সংস্করণের সাথে মিলে যাচ্ছে।",
        "The effective period overlaps another version of the rule {code}.",
    ),
    "FILE_TYPE_NOT_ALLOWED": (
        "এই ধরনের ফাইল গ্রহণযোগ্য নয়।",
        "This file type is not allowed.",
    ),
    "FILE_TOO_LARGE": (
        "ফাইলটি অনেক বড়। সর্বোচ্চ {max_mb} এমবি।",
        "The file is too large. Maximum {max_mb} MB.",
    ),
    "FILE_EMPTY": ("ফাইলটি খালি।", "The file is empty."),
    "SEQUENCE_ERROR": (
        "নম্বর তৈরি করা যায়নি। আবার চেষ্টা করুন।",
        "Could not generate a number. Please try again.",
    ),
    "server_error": ("সার্ভারে একটি ত্রুটি ঘটেছে।", "An unexpected server error occurred."),
}


def message_pair(code: str, /, **fmt: object) -> tuple[str, str]:
    """(bn, en) for a code; ``{placeholders}`` are filled from ``fmt``."""
    bn, en = MESSAGES.get(code, MESSAGES["server_error"])
    if fmt:
        bn = bn.format(**{k: bn_digits(v) for k, v in fmt.items()})
        en = en.format(**fmt)
    return bn, en
