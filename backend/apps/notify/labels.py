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
STATE = {
    "SUBMITTED": {"bn": "জমা হয়েছে", "en": "Submitted"},
    "IN_REVIEW": {"bn": "পর্যালোচনায়", "en": "In review"},
    "RETURNED": {"bn": "সংশোধনের জন্য ফেরত", "en": "Returned"},
    "APPROVED": {"bn": "অনুমোদিত", "en": "Approved"},
    "REJECTED": {"bn": "প্রত্যাখ্যাত", "en": "Rejected"},
    "ISSUED": {"bn": "ইস্যু হয়েছে", "en": "Issued"},
    "APPEALED": {"bn": "আপিল করা হয়েছে", "en": "Appealed"},
    "WITHDRAWN": {"bn": "প্রত্যাহৃত", "en": "Withdrawn"},
}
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
    return table.get(key, {"bn": key, "en": key})
