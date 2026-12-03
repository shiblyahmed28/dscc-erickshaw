"""Bangla words for the status values the Blue Book prints (X2.4). The backend has no other source
of Bangla enum labels (``notify/labels.py`` imports ``workflow``, which imports ``fleet``), so the
Blue Book keeps its own small tables. A test walks every enum value and fails when one has no
Bangla word, so a new status cannot reach the PDF as an English code."""

REGISTRATION_STATUS = {
    "ACTIVE": "সক্রিয়",
    "SUSPENDED": "স্থগিত",
    "CANCELLED": "বাতিল",
    "EXPIRED": "মেয়াদোত্তীর্ণ",
}
CERT_STATUS = {
    "PENDING_COUNTERSIGN": "প্রতিস্বাক্ষরের অপেক্ষায়",
    "VALID": "বৈধ",
    "EXPIRED": "মেয়াদোত্তীর্ণ",
    "REVOKED": "বাতিলকৃত",
}
CYCLE_STATUS = {
    "UPCOMING": "আসন্ন",
    "OPEN": "চলমান",
    "COMPLIANT": "পরিশোধিত",
    "OVERDUE": "বকেয়া",
    "WAIVED": "মওকুফ",
}
INVOICE_STATUS = {
    "UNPAID": "অপরিশোধিত",
    "PARTIAL": "আংশিক পরিশোধিত",
    "PAID": "পরিশোধিত",
    "CANCELLED": "বাতিল",
    "REFUNDED": "ফেরত",
}
CASE_STATUS = {
    "FILED": "দায়েরকৃত",
    "SETTLED": "নিষ্পত্তি",
    "FORWARDED_TO_COURT": "আদালতে প্রেরিত",
    "WITHDRAWN": "প্রত্যাহারকৃত",
}
ACCIDENT_STATUS = {
    "REPORTED": "অবহিত",
    "UNDER_INVESTIGATION": "তদন্তাধীন",
    "CLOSED": "নিষ্পত্তি",
    "FORWARDED": "আদালতে প্রেরিত",
    # a Blue Book printed before X4.2 keeps the old codes until its next refresh
    "FILED": "দায়েরকৃত",
    "SETTLED": "নিষ্পত্তি",
    "FORWARDED_TO_COURT": "আদালতে প্রেরিত",
    "WITHDRAWN": "প্রত্যাহারকৃত",
}
INVOICE_KIND = {
    "APPLICATION": "আবেদন ও নিবন্ধন ফি",
    "FITNESS": "ফিটনেস পরিদর্শন ফি",
    "RENEWAL": "বার্ষিক নবায়ন ফি",
    "REQUEST": "সেবা ফি",
    "MANUAL": "চালান",
    "FINE": "জরিমানা",
}
SHIFT = {"DAY": "দিন", "NIGHT": "রাত", "FULL": "পূর্ণ দিন"}
# the services after registration that the Blue Book lists (fitness has its own section)
SERVICE_TYPE = {
    "TRANSFER": "মালিকানা হস্তান্তর",
    "DUPLICATE_PLATE": "ডুপ্লিকেট নম্বর প্লেট",
    "DUPLICATE_BLUE_BOOK": "ডুপ্লিকেট ব্লু-বুক",
    "CANCEL": "নিবন্ধন বাতিল",
    "OWNER_CHANGE": "মালিকের তথ্য পরিবর্তন",
    "VEHICLE_CHANGE": "যানবাহন বা ব্যাটারির তথ্য পরিবর্তন",
    "DRIVER_CHANGE": "চালক পরিবর্তন",
}
YES = "হ্যাঁ"
NO = "না"


def word(table: dict[str, str], key: str) -> str:
    """The Bangla word for ``key``; an unknown value shows as it is stored (never empty)."""
    return table.get(key, key)
