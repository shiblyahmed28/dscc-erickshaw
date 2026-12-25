"""Finance enums (values UPPER_SNAKE, DATABASE.md §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class FeeCode(models.TextChoices):
    """Fixed fee codes (BUSINESS_RULES.md §3); adding one needs a developer and a migration."""

    FORM = "FORM", _("Application form")
    REG_2P = "REG_2P", _("Registration, 2 passengers")
    REG_4P = "REG_4P", _("Registration, 4 passengers")
    RENEW_2P = "RENEW_2P", _("Renewal, 2 passengers")
    RENEW_4P = "RENEW_4P", _("Renewal, 4 passengers")
    FITNESS = "FITNESS", _("Fitness inspection")
    DUP_PLATE = "DUP_PLATE", _("Duplicate plate")
    DUP_BLUE_BOOK = "DUP_BLUE_BOOK", _("Duplicate Blue Book")
    TRANSFER = "TRANSFER", _("Ownership transfer")
    # W8.1: services after registration (default 500 + VAT each, DSCC settings)
    OWNER_CHANGE = "OWNER_CHANGE", _("Owner data change")
    VEHICLE_CHANGE = "VEHICLE_CHANGE", _("Vehicle or battery change")
    DRIVER_CHANGE = "DRIVER_CHANGE", _("Driver change")
    LATE_RENEWAL = "LATE_RENEWAL", _("Late renewal")
    PLATE_PRINT = "PLATE_PRINT", _("Number plate print")
    CARD_PRINT = "CARD_PRINT", _("Registration card print")
    OWNER_INFO_CHANGE = "OWNER_INFO_CHANGE", _("Owner information change")
    # W10.1: enforcement fines (per offence, Police settings, payee GOB_TREASURY)
    FINE = "FINE", _("Fine (enforcement)")
    # X3.2: the licensing modules (REVISION_X §5; amounts in master settings, payee DSCC)
    MFR_APP = "MFR_APP", _("Manufacturer licence application")
    MFR_LIC = "MFR_LIC", _("Manufacturer licence")
    MFR_RENEW = "MFR_RENEW", _("Manufacturer licence renewal")
    MODEL_APP = "MODEL_APP", _("Model approval or quota increase")
    DL_LEARNER = "DL_LEARNER", _("Driving licence: learner permit")
    DL_LIC = "DL_LIC", _("Driving licence")
    DL_RENEW = "DL_RENEW", _("Driving licence renewal")
    GAR_APP = "GAR_APP", _("Garage or charging licence application")
    GAR_LIC = "GAR_LIC", _("Garage licence")
    GAR_RENEW = "GAR_RENEW", _("Garage licence renewal")
    CHG_LIC = "CHG_LIC", _("Charging point licence")
    CHG_RENEW = "CHG_RENEW", _("Charging point licence renewal")


# X3.2: the licence fees that carry no VAT by default (REVISION_X §5: the application fees)
LICENCE_FEES_NO_VAT = frozenset({"MFR_APP", "MODEL_APP", "DL_LEARNER", "GAR_APP"})

# passenger capacity a capacity-specific fee code applies to
CAPACITY_OF: dict[str, int] = {
    FeeCode.REG_2P: 2,
    FeeCode.REG_4P: 4,
    FeeCode.RENEW_2P: 2,
    FeeCode.RENEW_4P: 4,
}
CAPACITIES = (2, 4)


class InvoiceKind(models.TextChoices):
    APPLICATION = "APPLICATION", _("Application stage (form and registration fee)")
    FITNESS = "FITNESS", _("Fitness inspection")
    RENEWAL = "RENEWAL", _("Annual renewal")
    REQUEST = "REQUEST", _("Transfer or duplicate")
    MANUAL = "MANUAL", _("Raised by an officer")
    FINE = "FINE", _("Fine")


class InvoiceStatus(models.TextChoices):
    UNPAID = "UNPAID", _("Unpaid")
    PARTIAL = "PARTIAL", _("Partly paid")
    PAID = "PAID", _("Paid")
    CANCELLED = "CANCELLED", _("Cancelled")
    REFUNDED = "REFUNDED", _("Refunded")


# statuses that still count as money owed
OPEN_INVOICE_STATUSES = (InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL)


class PayChannel(models.TextChoices):
    """How an invoice was settled (P4.2: the online channels, bank deposit and the counter)."""

    MOCK = "MOCK", _("Test payment")
    COUNTER = "COUNTER", _("Counter receipt")
    BKASH = "BKASH", _("bKash")
    NAGAD = "NAGAD", _("Nagad")
    ROCKET = "ROCKET", _("Rocket")
    SSLCOMMERZ = "SSLCOMMERZ", _("SSLCommerz (cards and other wallets)")
    BANK = "BANK", _("Bank deposit")
    # W3.1: the channel buttons of the payment page
    EKPAY = "EKPAY", _("EkPay")
    JANATA = "JANATA", _("Janata Bank")
    DHAKA_BANK = "DHAKA_BANK", _("Dhaka Bank")
    BRAC = "BRAC", _("BRAC Bank")
    MTB = "MTB", _("Mutual Trust Bank")
    COMMUNITY = "COMMUNITY", _("Community Bank")
    SHIMANTO = "SHIMANTO", _("Shimanto Bank")
    DBBL_NEXUS = "DBBL_NEXUS", _("DBBL Nexus and Card")
    PAY_ORDER = "PAY_ORDER", _("Pay order")


# channels that go through a gateway redirect (one active attempt per invoice)
ONLINE_CHANNELS = (
    PayChannel.BKASH,
    PayChannel.NAGAD,
    PayChannel.ROCKET,
    PayChannel.SSLCOMMERZ,
    PayChannel.MOCK,
    PayChannel.EKPAY,
    PayChannel.JANATA,
    PayChannel.DHAKA_BANK,
    PayChannel.BRAC,
    PayChannel.MTB,
    PayChannel.COMMUNITY,
    PayChannel.SHIMANTO,
    PayChannel.DBBL_NEXUS,
)


class ChannelKind(models.TextChoices):
    """What a payment-page button does (W3.1)."""

    WALLET = "WALLET", _("Mobile wallet")
    BANK = "BANK", _("Bank")
    CARD = "CARD", _("Card")
    COUNTER = "COUNTER", _("Over the counter")
    PAY_ORDER = "PAY_ORDER", _("Pay order")


class PayeeCode(models.TextChoices):
    """Who a fee is paid to. The treasury receives the fees the Government keeps."""

    DSCC = "DSCC", _("Dhaka South City Corporation")
    GOB_TREASURY = "GOB_TREASURY", _("Government of Bangladesh treasury")


# fee code -> payee when a fee type is created without one; everything else is DSCC's
# X1.4: kept so old invoices stay readable; never billed or switched on again. OWNER_INFO_CHANGE
# was replaced by the W8.1 service fees (OWNER_CHANGE).
RETIRED_FEES = frozenset({FeeCode.OWNER_INFO_CHANGE})
TREASURY_FEES = frozenset({FeeCode.FITNESS, FeeCode.FINE})


class PaymentStatus(models.TextChoices):
    INITIATED = "INITIATED", _("Started")
    PENDING = "PENDING", _("Waiting for confirmation")
    SUCCESS = "SUCCESS", _("Paid")
    FAILED = "FAILED", _("Failed")
    CANCELLED = "CANCELLED", _("Cancelled")
    REVERSED = "REVERSED", _("Reversed")


OPEN_PAYMENT_STATUSES = (PaymentStatus.INITIATED, PaymentStatus.PENDING)


class TaxMode(models.TextChoices):
    PERCENT = "PERCENT", _("Percentage of the fee")
    FIXED = "FIXED", _("Fixed amount per unit")


class MushakStatus(models.TextChoices):
    ISSUED = "ISSUED", _("Issued")
    CANCELLED = "CANCELLED", _("Cancelled")


class RefundStatus(models.TextChoices):
    """A refund is asked for, decided by an administrator, then paid out and recorded (W3.2)."""

    REQUESTED = "REQUESTED", _("Waiting for the decision")
    APPROVED = "APPROVED", _("Approved, to be paid out")
    DENIED = "DENIED", _("Denied")
    PAID_OUT = "PAID_OUT", _("Paid out")


class RefundMethod(models.TextChoices):
    SAME_CHANNEL = "SAME_CHANNEL", _("Back through the same channel")
    BANK_TRANSFER = "BANK_TRANSFER", _("Bank transfer")
    CASH = "CASH", _("Cash")


class ReconStatus(models.TextChoices):
    OPEN = "OPEN", _("Open")
    RECONCILED = "RECONCILED", _("Reconciled")


class LineStatus(models.TextChoices):
    MATCHED = "MATCHED", _("Matched")
    MISSING_IN_SYSTEM = "MISSING_IN_SYSTEM", _("In the statement, not in the system")
    MISSING_IN_STATEMENT = "MISSING_IN_STATEMENT", _("In the system, not in the statement")
    AMOUNT_MISMATCH = "AMOUNT_MISMATCH", _("Amount differs")
    DUPLICATE_IN_STATEMENT = "DUPLICATE_IN_STATEMENT", _("Listed twice in the statement")
    OTHER_PAYEE = "OTHER_PAYEE", _("Money of another payee")


class LineResolution(models.TextChoices):
    NONE = "NONE", _("Not resolved")
    LINKED = "LINKED", _("Linked to a payment")
    EXPLAINED = "EXPLAINED", _("Explained")


class DayStatus(models.TextChoices):
    OPEN = "OPEN", _("Open")
    CLOSED = "CLOSED", _("Closed by the operator")
    VERIFIED = "VERIFIED", _("Verified by a supervisor")
