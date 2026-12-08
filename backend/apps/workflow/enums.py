"""Workflow enums (values UPPER_SNAKE, DATABASE.md §9 and §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class ApplicationType(models.TextChoices):
    NEW = "NEW", _("New registration")
    REGULARISE = "REGULARISE", _("Regularise an existing vehicle")
    TRANSFER = "TRANSFER", _("Ownership transfer")
    DUPLICATE_PLATE = "DUPLICATE_PLATE", _("Duplicate number plate")
    DUPLICATE_BLUE_BOOK = "DUPLICATE_BLUE_BOOK", _("Duplicate Blue Book")
    CANCEL = "CANCEL", _("Cancellation")
    DRIVER_CARD = "DRIVER_CARD", _("Driver card")
    GARAGE_LICENCE = "GARAGE_LICENCE", _("Garage licence")
    # W6.3: the yearly fitness inspection of a registered vehicle (own number, linked to the
    # original application)
    FITNESS_RENEWAL = "FITNESS_RENEWAL", _("Fitness renewal")
    # W8.1: services after registration (owner data, vehicle/battery, ownership transfer,
    # driver change). Each gets its own request number linked to the original application.
    OWNER_CHANGE = "OWNER_CHANGE", _("Owner data change")
    VEHICLE_CHANGE = "VEHICLE_CHANGE", _("Vehicle or battery change")
    DRIVER_CHANGE = "DRIVER_CHANGE", _("Driver change")
    # X3.2: licence applications (the licensing engine). GARAGE_LICENCE above is one of them
    # (garage and/or charging point).
    MANUFACTURER_LICENCE = "MANUFACTURER_LICENCE", _("Manufacturer licence")
    MODEL_APPROVAL = "MODEL_APPROVAL", _("Model approval")
    DRIVING_LICENCE = "DRIVING_LICENCE", _("Driving licence")
    LICENCE_RENEWAL = "LICENCE_RENEWAL", _("Licence renewal")


# X3.2: the application types that end in a licence (fee first, neutral states, ISSUE_LICENCE)
LICENCE_TYPES = (
    ApplicationType.MANUFACTURER_LICENCE,
    ApplicationType.MODEL_APPROVAL,
    ApplicationType.DRIVING_LICENCE,
    ApplicationType.GARAGE_LICENCE,
    ApplicationType.LICENCE_RENEWAL,
)

# X6.3: the types retired for new work. They cannot be started any more; the applications and the
# records that are already there stay readable (ADR-X54).
RETIRED_TYPES = (ApplicationType.DRIVER_CARD,)


class Channel(models.TextChoices):
    ONLINE = "ONLINE", _("Online")
    COUNTER = "COUNTER", _("Counter")


class ApplicationState(models.TextChoices):
    """The lifecycle of REVISION_W §2 (W5.1). Old values map as: AWAITING_PAYMENT → DRAFT with an
    unpaid form invoice; SUBMITTED / IN_REVIEW → the state of the stage that is open; APPROVED →
    REGISTERED; ISSUED → READY_FOR_COLLECTION (ADR-W-023)."""

    DRAFT = "DRAFT", _("Draft")
    FORM_BOUGHT = "FORM_BOUGHT", _("Form bought")
    FITNESS_FEE_DUE = "FITNESS_FEE_DUE", _("Fitness fee due")
    FITNESS_FEE_PAID = "FITNESS_FEE_PAID", _("Fitness fee paid")
    INSPECTION_SCHEDULED = "INSPECTION_SCHEDULED", _("Inspection scheduled")
    FITNESS_FAILED = "FITNESS_FAILED", _("Fitness failed")
    AWAITING_COUNTERSIGN = "AWAITING_COUNTERSIGN", _("Awaiting countersign")
    FITNESS_COMPLETED = "FITNESS_COMPLETED", _("Fitness completed")
    REGISTRATION_FEE_DUE = "REGISTRATION_FEE_DUE", _("Registration fee due")
    REGISTRATION_FEE_PAID = "REGISTRATION_FEE_PAID", _("Registration fee paid")
    UNDER_DSCC_VERIFICATION = "UNDER_DSCC_VERIFICATION", _("Under DSCC verification")
    RETURNED = "RETURNED", _("Returned")
    AWAITING_FINAL_APPROVAL = "AWAITING_FINAL_APPROVAL", _("Awaiting final approval")
    REJECTED = "REJECTED", _("Rejected")
    APPEALED = "APPEALED", _("Appealed")
    REGISTERED = "REGISTERED", _("Registered")
    READY_FOR_COLLECTION = "READY_FOR_COLLECTION", _("Ready for collection")
    COLLECTED = "COLLECTED", _("Collected")
    CANCELLED = "CANCELLED", _("Cancelled")
    WITHDRAWN = "WITHDRAWN", _("Withdrawn")
    # X3.2: neutral words for licence applications (the registration words above stay as they
    # are; RETURNED, REJECTED and WITHDRAWN are shared)
    APP_FEE_DUE = "APP_FEE_DUE", _("Application fee due")
    FORM_OPEN = "FORM_OPEN", _("Form open")
    SUBMITTED = "SUBMITTED", _("Submitted")
    UNDER_VERIFICATION = "UNDER_VERIFICATION", _("Under verification")
    UNDER_COMMITTEE_REVIEW = "UNDER_COMMITTEE_REVIEW", _("Under committee review")
    VISIT_SCHEDULED = "VISIT_SCHEDULED", _("Visit scheduled")
    EXAM_SCHEDULED = "EXAM_SCHEDULED", _("Exam scheduled")
    EXAM_PASSED = "EXAM_PASSED", _("Exam passed")
    EXAM_FAILED = "EXAM_FAILED", _("Exam failed")
    AWAITING_DECISION = "AWAITING_DECISION", _("Awaiting decision")
    LICENCE_FEE_DUE = "LICENCE_FEE_DUE", _("Licence fee due")
    AWAITING_ISSUE = "AWAITING_ISSUE", _("Awaiting issue")
    ISSUED = "ISSUED", _("Licence issued")


S = ApplicationState

# bn label, en label, shown to the citizen, next action (bn, en) for the tracker
STATE_INFO: dict[str, tuple[str, str, bool, str, str]] = {
    S.DRAFT: (
        "খসড়া", "Draft", True,
        "প্রাথমিক তথ্য দিন এবং ফরম কিনুন।", "Give the basic details and buy the form.",
    ),
    S.FORM_BOUGHT: (
        "ফরম কেনা হয়েছে", "Form bought", True,
        "ফরম-১ পূরণ করে জমা দিন।", "Fill in Form-1 and submit it.",
    ),
    S.FITNESS_FEE_DUE: (
        "ফিটনেস ফি বাকি", "Fitness fee due", True,
        "ফিটনেস ফি পরিশোধ করুন।", "Pay the fitness fee.",
    ),
    S.FITNESS_FEE_PAID: (
        "ফিটনেস ফি পরিশোধিত", "Fitness fee paid", True,
        "পরিদর্শনের সময় বুক করুন।", "Book an inspection slot.",
    ),
    S.INSPECTION_SCHEDULED: (
        "পরিদর্শন নির্ধারিত", "Inspection scheduled", True,
        "নির্ধারিত দিনে ই-রিকশা পরিদর্শনে আনুন।",
        "Bring the e-rickshaw to the inspection on the booked day.",
    ),
    S.FITNESS_FAILED: (
        "ফিটনেসে অকৃতকার্য", "Fitness failed", True,
        "পরিদর্শনে ই-রিকশা উত্তীর্ণ হয়নি। নোটিশটি পড়ুন।",
        "The e-rickshaw did not pass the inspection. Read the notice.",
    ),
    S.AWAITING_COUNTERSIGN: (
        "প্রতিস্বাক্ষরের অপেক্ষায়", "Awaiting countersign", True,
        "আপনার কিছু করার নেই: পরিদর্শনের ফল প্রতিস্বাক্ষর হচ্ছে।",
        "Nothing to do: the inspection result is being countersigned.",
    ),
    S.FITNESS_COMPLETED: (
        "ফিটনেস সম্পন্ন", "Fitness completed", True,
        "আপনার কিছু করার নেই: ফিটনেস সনদ তৈরি।", "Nothing to do: the fitness certificate is ready.",
    ),
    S.REGISTRATION_FEE_DUE: (
        "নিবন্ধন ফি বাকি", "Registration fee due", True,
        "নিবন্ধন ফি পরিশোধ করুন।", "Pay the registration fee.",
    ),
    S.REGISTRATION_FEE_PAID: (
        "নিবন্ধন ফি পরিশোধিত", "Registration fee paid", True,
        "আপনার কিছু করার নেই: {city_short_bn} আবেদন যাচাই করবে।",
        "Nothing to do: {city_short_en} will check the application.",
    ),
    S.UNDER_DSCC_VERIFICATION: (
        "{city_short_bn} যাচাই চলছে", "Under {city_short_en} verification", True,
        "আপনার কিছু করার নেই: {city_short_bn} নথি যাচাই করছে।",
        "Nothing to do: {city_short_en} is checking the documents.",
    ),
    S.RETURNED: (
        "সংশোধনের জন্য ফেরত", "Returned for correction", True,
        "যা চাওয়া হয়েছে তা ঠিক করে আবার জমা দিন।", "Correct what was asked and submit again.",
    ),
    S.AWAITING_FINAL_APPROVAL: (
        "চূড়ান্ত অনুমোদনের অপেক্ষায়", "Awaiting final approval", True,
        "আপনার কিছু করার নেই: চূড়ান্ত সিদ্ধান্তের অপেক্ষা।",
        "Nothing to do: waiting for the final decision.",
    ),
    S.REJECTED: (
        "প্রত্যাখ্যাত", "Rejected", True,
        "আবেদন প্রত্যাখ্যাত হয়েছে। সময়সীমার মধ্যে আপিল করতে পারেন।",
        "The application was rejected. You may appeal within the deadline.",
    ),
    S.APPEALED: (
        "আপিল করা হয়েছে", "Appealed", True,
        "আপনার আপিলের সিদ্ধান্ত হচ্ছে।", "Your appeal is being decided.",
    ),
    S.REGISTERED: (
        "নিবন্ধিত", "Registered", True,
        "অনুমোদিত: নিবন্ধন ইস্যু হচ্ছে।", "Approved: the registration is being issued.",
    ),
    S.READY_FOR_COLLECTION: (
        "সংগ্রহের জন্য প্রস্তুত", "Ready for collection", True,
        "পাঠানো কোড নিয়ে {city_short_bn} ডেস্ক থেকে প্লেট ও কাগজ সংগ্রহ করুন।",
        "Collect the plate and the papers at the {city_short_en} desk with the code sent to you.",
    ),
    S.COLLECTED: ("সংগৃহীত", "Collected", True, "সম্পন্ন।", "Done."),
    S.CANCELLED: (
        "বাতিল", "Cancelled", True, "এই আবেদন বাতিল হয়েছে।", "This application was cancelled.",
    ),
    S.WITHDRAWN: (
        "প্রত্যাহার করা", "Withdrawn", True,
        "আপনি এই আবেদন প্রত্যাহার করেছেন।", "You withdrew this application.",
    ),
    # X3.2: licence applications
    S.APP_FEE_DUE: (
        "আবেদন ফি বাকি", "Application fee due", True,
        "আবেদন ফি পরিশোধ করুন; তারপর ফরম খুলবে।", "Pay the application fee; the form opens then.",
    ),
    S.FORM_OPEN: (
        "ফরম খোলা", "Form open", True,
        "ফরম পূরণ করুন, নথি যুক্ত করুন এবং জমা দিন।",
        "Fill in the form, add the documents and submit.",
    ),
    S.SUBMITTED: (
        "জমা হয়েছে", "Submitted", True,
        "আপনার কিছু করার নেই: আবেদন যাচাইয়ের অপেক্ষায়।",
        "Nothing to do: the application waits for verification.",
    ),
    S.UNDER_VERIFICATION: (
        "যাচাই চলছে", "Under verification", True,
        "আপনার কিছু করার নেই: {city_short_bn} তথ্য ও নথি যাচাই করছে।",
        "Nothing to do: {city_short_en} is checking the details and documents.",
    ),
    S.UNDER_COMMITTEE_REVIEW: (
        "কমিটির পর্যালোচনায়", "Under committee review", True,
        "আপনার কিছু করার নেই: কমিটি আবেদনটি দেখছে।", "Nothing to do: the committee is reviewing it.",
    ),
    S.VISIT_SCHEDULED: (
        "পরিদর্শন নির্ধারিত", "Visit scheduled", True,
        "নির্ধারিত দিনে পরিদর্শনের জন্য প্রস্তুত থাকুন।", "Be ready for the visit on the set day.",
    ),
    S.EXAM_SCHEDULED: (
        "পরীক্ষা নির্ধারিত", "Exam scheduled", True,
        "নির্ধারিত সময়ে পরীক্ষায় উপস্থিত হন।", "Attend the exam at the set time.",
    ),
    S.EXAM_PASSED: (
        "পরীক্ষায় উত্তীর্ণ", "Exam passed", True,
        "আপনার কিছু করার নেই: সিদ্ধান্তের অপেক্ষা।", "Nothing to do: waiting for the decision.",
    ),
    S.EXAM_FAILED: (
        "পরীক্ষায় অনুত্তীর্ণ", "Exam failed", True,
        "নিয়ম অনুযায়ী আবার পরীক্ষা দিতে পারেন।", "You may take the exam again as the rules allow.",
    ),
    S.AWAITING_DECISION: (
        "সিদ্ধান্তের অপেক্ষায়", "Awaiting decision", True,
        "আপনার কিছু করার নেই: সিদ্ধান্তের অপেক্ষা।", "Nothing to do: waiting for the decision.",
    ),
    S.LICENCE_FEE_DUE: (
        "লাইসেন্স ফি বাকি", "Licence fee due", True,
        "অনুমোদিত: লাইসেন্স ফি পরিশোধ করুন।", "Approved: pay the licence fee.",
    ),
    S.AWAITING_ISSUE: (
        "ইস্যুর অপেক্ষায়", "Awaiting issue", True,
        "আপনার কিছু করার নেই: লাইসেন্স ইস্যু হচ্ছে।", "Nothing to do: the licence is being issued.",
    ),
    S.ISSUED: (
        "লাইসেন্স ইস্যু হয়েছে", "Licence issued", True,
        "সম্পন্ন: লাইসেন্স \"আমার লাইসেন্স\"-এ দেখুন।", "Done: see the licence under \"My licences\".",
    ),
}  # fmt: skip

# X3.2: a licence application on its way after the submit (the policy decides the order)
LICENCE_IN_PROGRESS_STATES = (
    S.SUBMITTED,
    S.UNDER_VERIFICATION,
    S.UNDER_COMMITTEE_REVIEW,
    S.VISIT_SCHEDULED,
    S.EXAM_SCHEDULED,
    S.EXAM_PASSED,
    S.EXAM_FAILED,
    S.AWAITING_DECISION,
    S.LICENCE_FEE_DUE,
    S.AWAITING_ISSUE,
)
# before the submit: the fee is not paid yet, or the form is open (the applicant edits it)
LICENCE_DRAFT_STATES = (S.APP_FEE_DUE, S.FORM_OPEN)
# open licence applications (counted against the per-NID licence limits)
LICENCE_OPEN_STATES = (*LICENCE_DRAFT_STATES, *LICENCE_IN_PROGRESS_STATES, S.RETURNED)

# W5.2: before Form-1 is submitted: the form is not bought yet (DRAFT) or bought (FORM_BOUGHT); the
# applicant edits it here
DRAFT_STATES = (S.DRAFT, S.FORM_BOUGHT)

# on the way (counted against the per-NID limit and the zone quota, watched by the 30-day clock)
IN_PROGRESS_STATES = (
    S.FORM_BOUGHT,
    S.FITNESS_FEE_DUE,
    S.FITNESS_FEE_PAID,
    S.INSPECTION_SCHEDULED,
    S.AWAITING_COUNTERSIGN,
    S.FITNESS_COMPLETED,
    S.REGISTRATION_FEE_DUE,
    S.REGISTRATION_FEE_PAID,
    S.UNDER_DSCC_VERIFICATION,
    S.AWAITING_FINAL_APPROVAL,
)
# states in which an application counts towards a person's limit and a zone's quota (§6): the
# ones on the way and an approved one whose registration is not issued yet
OPEN_STATES = (*IN_PROGRESS_STATES, S.REGISTERED)
# the same without a bought form whose Form-1 is not submitted yet: nothing is in review or counts
# against a zone quota before the submit (W5.2 audit)
IN_REVIEW_STATES = tuple(s for s in IN_PROGRESS_STATES if s != S.FORM_BOUGHT)
SUBMITTED_OPEN_STATES = (*IN_REVIEW_STATES, S.REGISTERED)
# states of an application that still counts against the applicant's NID limit: RETURNED and a
# failed fitness (re-inspection may follow) are waiting for the applicant, they are not dead
# (a bought form with no Form-1 submitted yet is not counted: nothing is registered by it, W5.2)
LIMIT_COUNTING_STATES = tuple(
    s for s in (*OPEN_STATES, S.RETURNED, S.FITNESS_FAILED) if s != S.FORM_BOUGHT
)
# X1.1: the only types that count toward the per-NID e-rickshaw limit (an allowlist, so a new
# type never counts by accident); requests on a registration, services, renewals never count
LIMIT_COUNTED_TYPES = (ApplicationType.NEW, ApplicationType.REGULARISE)
# an officer may correct the registration area while the application is on its way or returned
# (never before Form-1 is submitted)
AREA_CORRECTABLE_STATES = (*(x for x in IN_PROGRESS_STATES if x != S.FORM_BOUGHT), S.RETURNED)
# the application is over: nothing more happens to it
TERMINAL_STATES = (S.REJECTED, S.COLLECTED, S.CANCELLED, S.WITHDRAWN, S.ISSUED)
# after the registration exists (issued)
ISSUED_STATES = (S.READY_FOR_COLLECTION, S.COLLECTED)


class ModelChange(models.TextChoices):
    """What a manufacturer's MODEL_APPROVAL application asks for (X5.3)."""

    NEW_MODEL = "NEW_MODEL", _("A new model")
    QUOTA_INCREASE = "QUOTA_INCREASE", _("A larger quota for an approved model")


class ApplicationKind(models.TextChoices):
    """What the application is for (W5.1). Every later request gets its own number, linked to
    the original application through ``root_application``."""

    NEW_REGISTRATION = "NEW_REGISTRATION", _("New registration")
    FITNESS_RENEWAL = "FITNESS_RENEWAL", _("Fitness renewal")
    RENEWAL_FEE = "RENEWAL_FEE", _("Renewal fee")
    OWNER_CHANGE = "OWNER_CHANGE", _("Owner data change")
    VEHICLE_CHANGE = "VEHICLE_CHANGE", _("Vehicle or battery change")
    TRANSFER = "TRANSFER", _("Ownership transfer")
    DRIVER_CHANGE = "DRIVER_CHANGE", _("Driver change")
    DRIVER_LICENCE = "DRIVER_LICENCE", _("Driver licence")
    DUPLICATE_PLATE = "DUPLICATE_PLATE", _("Duplicate number plate")
    DUPLICATE_BLUE_BOOK = "DUPLICATE_BLUE_BOOK", _("Duplicate Blue Book")
    CANCEL = "CANCEL", _("Cancellation")
    # X3.2: licence applications, one series each
    MANUFACTURER_LICENCE = "MANUFACTURER_LICENCE", _("Manufacturer licence")
    MODEL_APPROVAL = "MODEL_APPROVAL", _("Model approval")
    DRIVING_LICENCE = "DRIVING_LICENCE", _("Driving licence")
    GARAGE_LICENCE = "GARAGE_LICENCE", _("Garage and charging licence")
    LICENCE_RENEWAL = "LICENCE_RENEWAL", _("Licence renewal")


# the kind an application type has when nothing else is said, and its number prefix
KIND_OF_TYPE: dict[str, str] = {
    ApplicationType.NEW: ApplicationKind.NEW_REGISTRATION,
    ApplicationType.REGULARISE: ApplicationKind.NEW_REGISTRATION,
    ApplicationType.TRANSFER: ApplicationKind.TRANSFER,
    ApplicationType.DUPLICATE_PLATE: ApplicationKind.DUPLICATE_PLATE,
    ApplicationType.DUPLICATE_BLUE_BOOK: ApplicationKind.DUPLICATE_BLUE_BOOK,
    ApplicationType.CANCEL: ApplicationKind.CANCEL,
    ApplicationType.DRIVER_CARD: ApplicationKind.DRIVER_LICENCE,
    ApplicationType.GARAGE_LICENCE: ApplicationKind.GARAGE_LICENCE,
    ApplicationType.MANUFACTURER_LICENCE: ApplicationKind.MANUFACTURER_LICENCE,
    ApplicationType.MODEL_APPROVAL: ApplicationKind.MODEL_APPROVAL,
    ApplicationType.DRIVING_LICENCE: ApplicationKind.DRIVING_LICENCE,
    ApplicationType.LICENCE_RENEWAL: ApplicationKind.LICENCE_RENEWAL,
    ApplicationType.FITNESS_RENEWAL: ApplicationKind.FITNESS_RENEWAL,
    ApplicationType.OWNER_CHANGE: ApplicationKind.OWNER_CHANGE,
    ApplicationType.VEHICLE_CHANGE: ApplicationKind.VEHICLE_CHANGE,
    ApplicationType.DRIVER_CHANGE: ApplicationKind.DRIVER_CHANGE,
}
NUMBER_PREFIX: dict[str, str] = {
    ApplicationKind.NEW_REGISTRATION: "APP",
    ApplicationKind.FITNESS_RENEWAL: "FTR",
    ApplicationKind.RENEWAL_FEE: "REN",
    ApplicationKind.OWNER_CHANGE: "OWC",
    ApplicationKind.VEHICLE_CHANGE: "VEH",
    ApplicationKind.TRANSFER: "TRF",
    ApplicationKind.DRIVER_CHANGE: "DRC",
    ApplicationKind.DRIVER_LICENCE: "DLC",
    ApplicationKind.DUPLICATE_PLATE: "DPL",
    ApplicationKind.DUPLICATE_BLUE_BOOK: "DBB",
    ApplicationKind.CANCEL: "CNL",
    ApplicationKind.MANUFACTURER_LICENCE: "MLA",
    ApplicationKind.MODEL_APPROVAL: "MDA",
    ApplicationKind.DRIVING_LICENCE: "DLA",
    ApplicationKind.GARAGE_LICENCE: "GLA",
    ApplicationKind.LICENCE_RENEWAL: "LRA",
}


class StageKind(models.TextChoices):
    """What a policy step waits for (W5.1)."""

    TASK = "TASK", _("A person decides (an officer, or the applicant)")
    PAYMENT = "PAYMENT", _("A fee is paid")
    BOOKING = "BOOKING", _("An inspection booking is confirmed")
    SYSTEM = "SYSTEM", _("The system does it")
    COMMITTEE = "COMMITTEE", _("A committee votes and its chair decides")  # X3.4


class StageOrganisation(models.TextChoices):
    """Whose work a step is: decides the queue, and the citizen's steps have no officer task."""

    DSCC = "DSCC", _("DSCC")
    POLICE = "POLICE", _("Police")
    CITIZEN = "CITIZEN", _("Applicant")
    SYSTEM = "SYSTEM", _("System")
    COMMITTEE = "COMMITTEE", _("Committee")  # X3.4


class CheckStatus(models.TextChoices):
    PASS = "PASS", _("Passed")
    WARN = "WARN", _("Needs a look")
    FAIL = "FAIL", _("Failed")
    SKIPPED = "SKIPPED", _("Not applicable")


class ChassisDecision(models.TextChoices):
    """What the approver decided for a manually entered chassis (R3.2)."""

    ADD_TO_MASTER = "ADD_TO_MASTER", _("Added to the chassis master")
    KEEP_MANUAL = "KEEP_MANUAL", _("Kept as a manual entry")


class Decision(models.TextChoices):
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")


class DocType(models.TextChoices):
    NID_COPY = "NID_COPY", _("NID copy")
    PHOTO = "PHOTO", _("Photo")
    FEE_RECEIPT = "FEE_RECEIPT", _("Fee receipt")
    FITNESS_CERT = "FITNESS_CERT", _("Fitness certificate")
    BUET_CLEARANCE = "BUET_CLEARANCE", _("BUET clearance")
    INSURANCE = "INSURANCE", _("Insurance")
    OWNERSHIP_PROOF = "OWNERSHIP_PROOF", _("Ownership proof")
    # X3.2: documents of the licence applications (required lists are settings)
    MEDICAL_CERT = "MEDICAL_CERT", _("Medical certificate")
    TRAINING_CERT = "TRAINING_CERT", _("Training certificate")
    EDUCATION_CERT = "EDUCATION_CERT", _("Education certificate")
    TRADE_LICENCE = "TRADE_LICENCE", _("Trade licence")
    COMPANY_REG = "COMPANY_REG", _("Company registration")
    TIN_CERT = "TIN_CERT", _("TIN certificate")
    PREMISES_DEED = "PREMISES_DEED", _("Ownership or rent deed of the premises")
    FIRE_SAFETY = "FIRE_SAFETY", _("Fire safety clearance")
    ELECTRICITY = "ELECTRICITY", _("Electricity connection papers")
    MODEL_SPEC = "MODEL_SPEC", _("Model specification")
    OTHER = "OTHER", _("Other")


class DocStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    VERIFIED = "VERIFIED", _("Verified")
    REJECTED = "REJECTED", _("Rejected")


class EventType(models.TextChoices):
    CREATED = "CREATED", _("Created")
    STEP_SKIPPED = "STEP_SKIPPED", _("Step skipped")
    SUBMITTED = "SUBMITTED", _("Submitted")
    STEP_APPROVED = "STEP_APPROVED", _("Step approved")
    RETURNED = "RETURNED", _("Returned")
    CLARIFICATION_REQUESTED = "CLARIFICATION_REQUESTED", _("Clarification requested")
    CLARIFIED = "CLARIFIED", _("Clarified")
    ESCALATED = "ESCALATED", _("Escalated")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
    ISSUED = "ISSUED", _("Issued")
    APPEALED = "APPEALED", _("Appealed")
    APPEAL_DECIDED = "APPEAL_DECIDED", _("Appeal decided")
    WITHDRAWN = "WITHDRAWN", _("Withdrawn")
    FORM_BOUGHT = "FORM_BOUGHT", _("Form bought")
    COMMENT = "COMMENT", _("Comment")


class Flag(models.TextChoices):
    """Warnings attached to an application (never blocking here, except AGE_CHECK at submit)."""

    DUPLICATE_CHASSIS = "DUPLICATE_CHASSIS", _("Duplicate chassis number")
    DUPLICATE_MOTOR = "DUPLICATE_MOTOR", _("Duplicate motor number")
    OVER_NID_LIMIT = "OVER_NID_LIMIT", _("Over the per-NID limit")
    NID_UNVERIFIED = "NID_UNVERIFIED", _("NID not verified")
    NID_MISSING = "NID_MISSING", _("NID not recorded")
    # X6.1: the flag is raised on the driving application, where the applicant is the **driver**,
    # not the owner of an e-rickshaw — so the label does not say "owner"
    AGE_CHECK = "AGE_CHECK", _("Applicant below the minimum age")
    QUOTA_FULL = "QUOTA_FULL", _("Zone quota reached")
    MISSING_FITNESS = "MISSING_FITNESS", _("No fitness certificate yet")
    CITIZEN_LINK_UNVERIFIED = "CITIZEN_LINK_UNVERIFIED", _("Citizen link not verified")
    FEE_PENDING_DSCC = "FEE_PENDING_DSCC", _("Fee not decided by DSCC yet")
    CHASSIS_NOT_IN_MASTER = "CHASSIS_NOT_IN_MASTER", _("Chassis not in the DSCC chassis master")
    CHASSIS_UNAVAILABLE = "CHASSIS_UNAVAILABLE", _("Chassis taken after an appeal")
    DOCUMENT_BLURRY = "DOCUMENT_BLURRY", _("A document photo may be blurred")
    # W5.2: a paper form sold before the system; kept to the end of the application
    FORM_FEE_OUTSIDE_SYSTEM = "FORM_FEE_OUTSIDE_SYSTEM", _("Form fee paid outside the system")
    # W7 audit: the form-fee payment of a submitted application was reversed
    FORM_FEE_REVERSED = "FORM_FEE_REVERSED", _("Form fee payment reversed")
    # X10.3 audit (X3.2): the application or renewal fee of a licence application was reversed
    APP_FEE_REVERSED = "APP_FEE_REVERSED", _("Application fee payment reversed")
    # X2.6: the national NID hub could not be asked (HUB_FAIL_MODE=ALLOW); other cities unknown
    HUB_UNAVAILABLE = "HUB_UNAVAILABLE", _("National NID hub not reachable")


BLOCKING_FLAGS = (Flag.AGE_CHECK,)
# set by an action, not by the form: the wizard's validation never removes them
STICKY_FLAGS = (Flag.FORM_FEE_OUTSIDE_SYSTEM, Flag.FORM_FEE_REVERSED, Flag.APP_FEE_REVERSED)


class FormSource(models.TextChoices):
    """How the form fee reached DSCC (W5.2). LEGACY: a paper form sold before the system."""

    ONLINE = "ONLINE", _("Online")
    COUNTER = "COUNTER", _("Over the counter")
    PAY_ORDER = "PAY_ORDER", _("Pay order")
    LEGACY = "LEGACY", _("Paper form (outside the system)")


class StepMode(models.TextChoices):
    ANY_ONE = "ANY_ONE", _("Any one approver")
    ALL = "ALL", _("Every eligible approver")
    MIN_N = "MIN_N", _("At least N approvers")


class StepStatus(models.TextChoices):
    PENDING = "PENDING", _("Waiting")
    ACTIVE = "ACTIVE", _("Open")
    DONE = "DONE", _("Done")
    SKIPPED = "SKIPPED", _("Skipped")  # nothing to do (no fee active, an auto-skip rule)
    CANCELLED = "CANCELLED", _("Cancelled")


class TaskStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
    RETURNED = "RETURNED", _("Returned")
    SKIPPED = "SKIPPED", _("Skipped")
    ESCALATED = "ESCALATED", _("Escalated")
    CANCELLED = "CANCELLED", _("Cancelled")


OPEN_TASK_STATUSES = (TaskStatus.PENDING, TaskStatus.ESCALATED)


class SlaState(models.TextChoices):
    GREEN = "GREEN", _("On time")
    AMBER = "AMBER", _("Due soon")
    RED = "RED", _("Overdue")


class AppealSubject(models.TextChoices):
    APPLICATION = "APPLICATION", _("Application")
    CASE = "CASE", _("Enforcement case")  # P6.2


class AppealDecision(models.TextChoices):
    UPHELD = "UPHELD", _("Rejection upheld")
    OVERTURNED = "OVERTURNED", _("Rejection overturned")


# the application types whose approval issues a registration
ISSUING_TYPES = (ApplicationType.NEW, ApplicationType.REGULARISE)
