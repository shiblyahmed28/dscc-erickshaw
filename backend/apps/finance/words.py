"""Amounts in words, Bangla and English, in the lakh/crore system (invoice PDFs)."""

from decimal import ROUND_HALF_UP, Decimal

BN = [
    "শূন্য",
    "এক",
    "দুই",
    "তিন",
    "চার",
    "পাঁচ",
    "ছয়",
    "সাত",
    "আট",
    "নয়",
    "দশ",
    "এগারো",
    "বারো",
    "তেরো",
    "চৌদ্দ",
    "পনেরো",
    "ষোলো",
    "সতেরো",
    "আঠারো",
    "উনিশ",
    "বিশ",
    "একুশ",
    "বাইশ",
    "তেইশ",
    "চব্বিশ",
    "পঁচিশ",
    "ছাব্বিশ",
    "সাতাশ",
    "আটাশ",
    "ঊনত্রিশ",
    "ত্রিশ",
    "একত্রিশ",
    "বত্রিশ",
    "তেত্রিশ",
    "চৌত্রিশ",
    "পঁয়ত্রিশ",
    "ছত্রিশ",
    "সাঁইত্রিশ",
    "আটত্রিশ",
    "ঊনচল্লিশ",
    "চল্লিশ",
    "একচল্লিশ",
    "বিয়াল্লিশ",
    "তেতাল্লিশ",
    "চুয়াল্লিশ",
    "পঁয়তাল্লিশ",
    "ছেচল্লিশ",
    "সাতচল্লিশ",
    "আটচল্লিশ",
    "ঊনপঞ্চাশ",
    "পঞ্চাশ",
    "একান্ন",
    "বায়ান্ন",
    "তিপ্পান্ন",
    "চুয়ান্ন",
    "পঞ্চান্ন",
    "ছাপ্পান্ন",
    "সাতান্ন",
    "আটান্ন",
    "ঊনষাট",
    "ষাট",
    "একষট্টি",
    "বাষট্টি",
    "তেষট্টি",
    "চৌষট্টি",
    "পঁয়ষট্টি",
    "ছেষট্টি",
    "সাতষট্টি",
    "আটষট্টি",
    "ঊনসত্তর",
    "সত্তর",
    "একাত্তর",
    "বাহাত্তর",
    "তিয়াত্তর",
    "চুয়াত্তর",
    "পঁচাত্তর",
    "ছিয়াত্তর",
    "সাতাত্তর",
    "আটাত্তর",
    "ঊনআশি",
    "আশি",
    "একাশি",
    "বিরাশি",
    "তিরাশি",
    "চুরাশি",
    "পঁচাশি",
    "ছিয়াশি",
    "সাতাশি",
    "অষ্টাশি",
    "ঊননব্বই",
    "নব্বই",
    "একানব্বই",
    "বিরানব্বই",
    "তিরানব্বই",
    "চুরানব্বই",
    "পঁচানব্বই",
    "ছিয়ানব্বই",
    "সাতানব্বই",
    "আটানব্বই",
    "নিরানব্বই",
]
EN_SMALL = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
EN_TENS = ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _en_below_100(n: int) -> str:
    if n < 20:
        return EN_SMALL[n]
    tens, ones = divmod(n, 10)
    return EN_TENS[tens] + (f"-{EN_SMALL[ones]}" if ones else "")


def _en_below_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append(f"{EN_SMALL[hundreds]} hundred")
    if rest:
        parts.append(_en_below_100(rest))
    return " ".join(parts)


def number_en(n: int) -> str:
    """Whole number in English with lakh and crore (``1250000`` → twelve lakh fifty thousand)."""
    if n == 0:
        return "zero"
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    parts = []
    if crore:
        parts.append(f"{number_en(crore)} crore")
    if lakh:
        parts.append(f"{_en_below_100(lakh)} lakh")
    if thousand:
        parts.append(f"{_en_below_100(thousand)} thousand")
    if n:
        parts.append(_en_below_1000(n))
    return " ".join(parts)


def number_bn(n: int) -> str:
    """Whole number in Bangla (``10100`` → দশ হাজার একশত)."""
    if n == 0:
        return BN[0]
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    hundred, rest = divmod(n, 100)
    parts = []
    if crore:
        parts.append(f"{number_bn(crore)} কোটি")
    if lakh:
        parts.append(f"{BN[lakh]} লক্ষ")
    if thousand:
        parts.append(f"{BN[thousand]} হাজার")
    if hundred:
        parts.append(f"{BN[hundred]}শত")
    if rest:
        parts.append(BN[rest])
    return " ".join(parts)


def _split(amount: Decimal) -> tuple[int, int]:
    q = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole, paise = divmod(int(q * 100), 100)
    return whole, paise


def amount_in_words_en(amount: Decimal) -> str:
    whole, paise = _split(amount)
    text = f"{number_en(whole)} taka"
    if paise:
        text += f" and {number_en(paise)} paisa"
    return f"{text[0].upper()}{text[1:]} only"


def amount_in_words_bn(amount: Decimal) -> str:
    whole, paise = _split(amount)
    text = f"{number_bn(whole)} টাকা"
    if paise:
        text += f" {number_bn(paise)} পয়সা"
    return f"{text} মাত্র"
