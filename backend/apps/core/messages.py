"""Bilingual messages for the error envelope (API.md §1): code -> (bn, en)."""

MESSAGES: dict[str, tuple[str, str]] = {
    "validation": ("প্রদত্ত তথ্য সঠিক নয়।", "The submitted data is invalid."),
    "not_authenticated": ("অনুগ্রহ করে লগইন করুন।", "Authentication is required."),
    "authentication_failed": ("লগইন তথ্য সঠিক নয়।", "Authentication failed."),
    "permission_denied": ("এই কাজের অনুমতি আপনার নেই।", "You do not have permission to do this."),
    "not_found": ("অনুসন্ধানকৃত তথ্য পাওয়া যায়নি।", "The requested resource was not found."),
    "method_not_allowed": ("এই পদ্ধতি অনুমোদিত নয়।", "Method not allowed."),
    "throttled": (
        "অনেক বেশি অনুরোধ। কিছুক্ষণ পরে চেষ্টা করুন।",
        "Too many requests. Please try again later.",
    ),
    "server_error": ("সার্ভারে একটি ত্রুটি ঘটেছে।", "An unexpected server error occurred."),
}


def message_pair(code: str) -> tuple[str, str]:
    return MESSAGES.get(code, MESSAGES["server_error"])
