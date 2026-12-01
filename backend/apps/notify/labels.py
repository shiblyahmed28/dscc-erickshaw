"""Words used inside messages, in both languages (the backend has no other source of Bangla UI
labels). Only values safe to show: no identity numbers."""

TYPE = {
    "NEW": {"bn": "নতুন নিবন্ধন", "en": "New registration"},
    "REGULARISE": {"bn": "নিয়মিতকরণ", "en": "Regularisation"},
    "TRANSFER": {"bn": "মালিকানা হস্তান্তর", "en": "Ownership transfer"},
    "DUPLICATE_PLATE": {"bn": "ডুপ্লিকেট প্লেট", "en": "Duplicate plate"},
    "DUPLICATE_BLUE_BOOK": {"bn": "ডুপ্লিকেট ব্লু-বুক", "en": "Duplicate Blue Book"},
    "CANCEL": {"bn": "নিবন্ধন বাতিল", "en": "Registration cancellation"},
    "DRIVER_CARD": {"bn": "চালক কার্ড", "en": "Driver card"},
    "GARAGE_LICENCE": {"bn": "গ্যারেজ লাইসেন্স", "en": "Garage licence"},
}


def _states() -> dict[str, dict[str, str]]:
    from apps.workflow.enums import STATE_INFO  # one source for the status words (W5.1)

    return {code: {"bn": info[0], "en": info[1]} for code, info in STATE_INFO.items()}


STATE = _states()
INVOICE_KIND = {
    "APPLICATION": {"bn": "আবেদন ও নিবন্ধন ফি", "en": "Application and registration fee"},
    "FITNESS": {"bn": "ফিটনেস পরিদর্শন ফি", "en": "Fitness inspection fee"},
    "RENEWAL": {"bn": "বার্ষিক নবায়ন ফি", "en": "Annual renewal fee"},
    "REQUEST": {"bn": "সেবা ফি", "en": "Service fee"},
    "MANUAL": {"bn": "চালান", "en": "Invoice"},
    "FINE": {"bn": "জরিমানা", "en": "Fine"},
}
DECISION = {
    "UPHELD": {"bn": "প্রত্যাখ্যান বহাল", "en": "rejection upheld"},
    "OVERTURNED": {"bn": "প্রত্যাখ্যান বাতিল", "en": "rejection overturned"},
}


def pair(table: dict[str, dict[str, str]], key: str) -> dict[str, str]:
    from apps.core import city

    found = table.get(key, {"bn": key, "en": key})
    return {"bn": city.fill(found["bn"]), "en": city.fill(found["en"])}  # the city's words (X2.5)
