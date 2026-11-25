"""The payment page's buttons (W3.1): the channel master and which of its channels may be paid now.

Online channels need a gateway (the labelled mock in ``PAYMENT_MODE=mock``, a real adapter once
enabled); the counter and the pay order are recorded by an operator of the payee, so they are
always listed. A channel without a master row (Nagad, Rocket, SSLCommerz) keeps the old rule."""

from typing import Any

from integrations.payments import available_online_channels

from .enums import ChannelKind
from .models import PaymentChannel

# code, bn, en, kind, logo, online, sort: the master the migration seeds; made again when a database
# lost it (a test flush) and by ``seed_fees``
DEFAULT_CHANNELS: tuple[tuple[str, str, str, str, str, bool, int], ...] = (
    ("BKASH", "বিকাশ", "bKash", "WALLET", "bkash", True, 10),
    ("EKPAY", "ইকপে", "EkPay", "WALLET", "ekpay", True, 20),
    ("JANATA", "জনতা ব্যাংক", "Janata Bank", "BANK", "janata", True, 30),
    ("DHAKA_BANK", "ঢাকা ব্যাংক", "Dhaka Bank", "BANK", "dhaka-bank", True, 40),
    ("BRAC", "ব্র্যাক ব্যাংক", "BRAC Bank", "BANK", "brac", True, 50),
    ("MTB", "মিউচুয়াল ট্রাস্ট ব্যাংক", "Mutual Trust Bank", "BANK", "mtb", True, 60),
    ("COMMUNITY", "কমিউনিটি ব্যাংক", "Community Bank", "BANK", "community", True, 70),
    ("SHIMANTO", "সীমান্ত ব্যাংক", "Shimanto Bank", "BANK", "shimanto", True, 80),
    ("DBBL_NEXUS", "ডিবিবিএল নেক্সাস ও কার্ড", "DBBL Nexus and Card", "CARD", "dbbl", True, 90),
    ("COUNTER", "কাউন্টারে", "Over the counter", "COUNTER", "counter", False, 100),
    ("PAY_ORDER", "পে অর্ডার", "Pay order", "PAY_ORDER", "pay-order", False, 110),
)


def ensure_master() -> int:
    """Create the channels that are missing (never touches an edited row); returns how many."""
    made = 0
    for code, bn, en, kind, logo, online, sort in DEFAULT_CHANNELS:
        _, created = PaymentChannel.objects.get_or_create(
            code=code,
            defaults={
                "name_bn": bn,
                "name_en": en,
                "kind": kind,
                "logo": logo,
                "is_online": online,
                "sort_order": sort,
            },
        )
        made += int(created)
    return made


def offered(code: str) -> bool:
    """May a payer pay online through this channel now? The master can switch a channel off."""
    if code not in available_online_channels():
        return False
    row = PaymentChannel.objects.filter(code=code).first()
    return row is None or row.is_active


def listing() -> list[dict[str, Any]]:
    """Every active button in order, with how it is paid: a hosted CHECKOUT, or recorded by the
    payee's operator at the COUNTER or as a PAY_ORDER."""
    online = set(available_online_channels())
    ensure_master()
    rows = []
    for ch in PaymentChannel.objects.filter(is_active=True):
        if ch.is_online and ch.code not in online:
            continue  # a bank whose adapter is not enabled is not offered
        mode = (
            "CHECKOUT"
            if ch.is_online
            else ("COUNTER" if ch.kind == ChannelKind.COUNTER else "PAY_ORDER")
        )
        rows.append(
            {
                "code": ch.code,
                "name_bn": ch.name_bn,
                "name_en": ch.name_en,
                "kind": ch.kind,
                "logo": ch.logo,
                "mode": mode,
                "sort_order": ch.sort_order,
            }
        )
    return rows
