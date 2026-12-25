"""Names of the events that can notify (W2.2), in both languages: ``code → (bn, en)``.

Every code that is emitted (``events.emit``) or has a context builder must be listed here (or in
``INTERNAL``); a test fails when one is missing, so the matrix never shows a bare code. A later
sub-phase adds its events here and in ``catalogue`` (one line each)."""

NAMES: dict[str, tuple[str, str]] = {
    "application.submitted": ("আবেদন জমা হয়েছে", "Application submitted"),
    "form.expired": ("ফরমের মেয়াদ শেষ", "Form expired"),
    "application.form_number_failed": (
        "ফরম ফি দেওয়ার পর নম্বর ইস্যু ব্যর্থ",
        "Number not issued after the form fee",
    ),
    "form.bought": ("ফরম কেনা হয়েছে", "Form bought"),
    "booking.requested": ("পরিদর্শনের বুকিং অনুরোধ", "Inspection booking requested"),
    "booking.confirmed": ("পরিদর্শনের বুকিং নিশ্চিত", "Inspection booking confirmed"),
    "booking.rescheduled": ("পরিদর্শনের সময় বদল", "Inspection time changed"),
    "booking.cancelled": ("পরিদর্শনের বুকিং বাতিল", "Inspection booking cancelled"),
    "booking.no_show": ("পরিদর্শনে অনুপস্থিত", "Inspection no-show"),
    "booking.reminder_day": ("পরিদর্শনের অনুস্মারক (আগের দিন)", "Inspection reminder (day before)"),
    "booking.reminder_soon": (
        "পরিদর্শনের অনুস্মারক (কয়েক ঘণ্টা আগে)",
        "Inspection reminder (hours before)",
    ),
    "application.in_review": ("আবেদন পর্যালোচনায়", "Application in review"),
    "application.returned": ("আবেদন সংশোধনের জন্য ফেরত", "Application returned for correction"),
    "application.clarification_requested": ("ব্যাখ্যা চাওয়া হয়েছে", "Clarification requested"),
    "application.clarified": ("ব্যাখ্যা দেওয়া হয়েছে", "Clarification given"),
    "application.approved": ("আবেদন অনুমোদিত", "Application approved"),
    "application.rejected": ("আবেদন প্রত্যাখ্যাত", "Application rejected"),
    "application.withdrawn": ("আবেদন প্রত্যাহার", "Application withdrawn"),
    "application.appealed": ("আপিল করা হয়েছে", "Appeal filed"),
    "application.reg_fee_reversed": (
        "নিবন্ধন ফি ফেরত নেওয়া হয়েছে",
        "Registration fee payment reversed",
    ),
    "registration.handed_over": ("নথি হস্তান্তর সম্পন্ন", "Documents handed over"),
    "registration.service_done": ("সেবা সম্পন্ন", "Service completed"),
    "application.reg_fee_due_soon": (
        "নিবন্ধন ফির সময়সীমা ঘনিয়ে আসছে",
        "Registration fee deadline near",
    ),
    "application.reg_fee_cancelled": (
        "নিবন্ধন ফি না দেওয়ায় আবেদন বাতিল",
        "Application cancelled: registration fee not paid",
    ),
    "application.decision_warning": ("সিদ্ধান্তের সময়সীমা ঘনিয়ে আসছে", "Decision deadline near"),
    "application.decision_overdue": ("সিদ্ধান্তের সময়সীমা পেরিয়েছে", "Decision deadline passed"),
    "application.fitness_failed": ("ফিটনেসে অকৃতকার্য", "Fitness failed"),
    "appeal.decided": ("আপিলের সিদ্ধান্ত", "Appeal decided"),
    "appeal.letter_failed": ("আপিলের চিঠি তৈরি ব্যর্থ", "Appeal letter could not be made"),
    "task.assigned": ("কাজ বরাদ্দ", "Task assigned"),
    "task.claimed": ("কাজ গ্রহণ", "Task claimed"),
    "task.approved": ("কাজ অনুমোদিত", "Task approved"),
    "task.reassigned": ("কাজ পুনঃবরাদ্দ", "Task reassigned"),
    "task.escalated": ("কাজ ঊর্ধ্বতনের কাছে", "Task escalated"),
    "task.sla_amber": ("সময়সীমা প্রায় শেষ", "Deadline near"),
    "task.sla_breached": ("সময়সীমা পেরিয়েছে", "Deadline missed"),
    "registration.issued": ("নিবন্ধন ইস্যু", "Registration issued"),
    "registration.transferred": ("নিবন্ধন হস্তান্তর", "Registration transferred"),
    "registration.cancelled": ("নিবন্ধন বাতিল", "Registration cancelled"),
    "registration.suspended": ("নিবন্ধন স্থগিত", "Registration suspended"),
    "registration.reinstated": ("নিবন্ধন পুনরায় সচল", "Registration reinstated"),
    "registration.qr_reissued": ("কিউআর পুনরায় ইস্যু", "QR code re-issued"),
    "registration.life_ending": ("নিবন্ধনের মেয়াদ শেষ হচ্ছে", "Registration life ending"),
    "registration.documents_needed": ("নিবন্ধনের কাগজ প্রয়োজন", "Registration documents needed"),
    "issuance.failed": ("ইস্যু ব্যর্থ", "Issuance failed"),
    "fitness.inspected": ("ফিটনেস পরিদর্শন হয়েছে", "Fitness inspected"),
    "fitness.passed": ("ফিটনেস উত্তীর্ণ", "Fitness passed"),
    "fitness.failed": ("ফিটনেস অনুত্তীর্ণ", "Fitness failed"),
    "fitness.countersigned": ("ফিটনেস প্রতিস্বাক্ষর", "Fitness countersigned"),
    "fitness.revoked": ("ফিটনেস বাতিল", "Fitness revoked"),
    "fitness.expired": ("ফিটনেসের মেয়াদ শেষ", "Fitness expired"),
    "fitness.renewal_due": ("ফিটনেস নবায়নের সময় হয়েছে", "Fitness renewal due"),
    "invoice.created": ("চালান তৈরি", "Invoice created"),
    "invoice.cancelled": ("চালান বাতিল", "Invoice cancelled"),
    "payment.received": ("পেমেন্ট গৃহীত", "Payment received"),
    "payment.failed": ("পেমেন্ট ব্যর্থ", "Payment failed"),
    "payment.reversed": ("পেমেন্ট ফেরত", "Payment reversed"),
    "payment.mismatch": ("পেমেন্টে অমিল", "Payment mismatch"),
    "renewal.due": ("নবায়নের সময় হয়েছে", "Renewal due"),
    "renewal.overdue": ("নবায়ন বিলম্বিত", "Renewal overdue"),
    "nid_limit.flagged": ("এনআইডি সীমা অতিক্রম", "NID limit exceeded"),
    "nid_limit.owner_flagged": ("মালিকের এনআইডি সীমা অতিক্রম", "Owner over the NID limit"),
    # ---------------------------------------------------------------- Enforcement (W10.1)
    "enforcement.case_filed": ("মামলা দায়ের", "Case filed"),
    "enforcement.case_settled": ("মামলা নিষ্পত্তি", "Case settled"),
    "enforcement.case_forwarded": ("আদালতে পাঠানো", "Case forwarded to court"),
    "enforcement.case_withdrawn": ("মামলা প্রত্যাহার", "Case withdrawn"),
    "enforcement.case_reopened": ("মামলা আবার খোলা", "Case reopened (fine payment reversed)"),
    "fine.due_reminder": ("জরিমানার অনুস্মারক", "Fine due reminder"),  # X4.1
    # ---------------------------------------------------------------- Accidents (W10.2)
    "accident.recorded": ("দুর্ঘটনা নথিভুক্ত", "Accident recorded"),
    "accident.status_changed": ("দুর্ঘটনার অবস্থা বদল", "Accident status changed"),  # X4.2
    "invoice.paid": ("চালান পরিশোধিত", "Invoice paid"),
    "application.stage_resume_failed": (
        "পেমেন্টের পর পরের ধাপ খোলা ব্যর্থ",
        "Next stage after payment failed to open",
    ),
    "issuance.documents_failed": ("ইস্যুর কাগজ তৈরি ব্যর্থ", "Issuance documents failed"),
    "rejection.letter_failed": ("প্রত্যাখ্যানের চিঠি তৈরি ব্যর্থ", "Rejection letter failed"),
    "scan.recorded": ("স্ক্যান নথিভুক্ত", "Scan recorded"),
    "fitness.refused": ("ফিটনেস প্রত্যাখ্যাত", "Fitness refused"),
    # X3.1 (ADR-X31): no longer sent; the licence events replace them (kept for old log rows)
    "manufacturer.licence_expiring": (
        "প্রস্তুতকারকের লাইসেন্স শেষ হচ্ছে (আর পাঠানো হয় না)",
        "Manufacturer licence ending soon (no longer sent)",
    ),
    "manufacturer.licence_expired": (
        "প্রস্তুতকারকের লাইসেন্স শেষ (আর পাঠানো হয় না)",
        "Manufacturer licence expired (no longer sent)",
    ),
    "chassis.batch_submitted": ("চেসিস তালিকা জমা", "Chassis list submitted"),
    "chassis.batch_verified": ("চেসিস যাচাই সম্পন্ন", "Chassis verified, awaiting approval"),
    "chassis.batch_reviewed": ("চেসিসের সিদ্ধান্ত", "Chassis decision"),
    "chassis.suspicious_attempt": ("সন্দেহজনক চেসিস: স্থগিত", "Suspicious chassis: frozen"),
    "chassis.duplicate_found": (
        "সদৃশ চেসিস নম্বর: স্থগিত হয়নি",
        "Duplicate chassis number: not frozen",
    ),
    "chassis.protection_changed": ("চেসিস সুরক্ষা বদলেছে", "Chassis protection changed"),
    "chassis.mismatch": ("পরিদর্শনে যন্ত্রাংশ মেলেনি", "Parts did not match at inspection"),
    "chassis.chip_mismatch": ("চেসিস চিপ মেলেনি", "Chassis chip did not match"),
    "notify.daily_cap_near": ("দৈনিক ইমেইল সীমার কাছাকাছি", "Daily email cap near"),
    # X9.3: an officer changed a citizen account
    "citizen_account.contact_changed": (
        "লগইনের মোবাইল বা ইমেইল বদলানো হয়েছে",
        "Sign-in contact changed by an officer",
    ),
    "citizen_account.password_reset_by_officer": (
        "কর্মকর্তা পাসওয়ার্ড রিসেট লিংক পাঠিয়েছেন",
        "Password reset link sent by an officer",
    ),
    "citizen_account.locked": ("অ্যাকাউন্ট লক করা হয়েছে", "Account locked"),
    "citizen_account.unlocked": ("অ্যাকাউন্ট আনলক করা হয়েছে", "Account unlocked"),
    "citizen_account.password_set_by_officer": (
        "কর্মকর্তা অস্থায়ী পাসওয়ার্ড দিয়েছেন",
        "Temporary password set by an officer",
    ),
    "citizen_account.signed_out_by_officer": (
        "কর্মকর্তা সব সেশন শেষ করেছেন",
        "All sessions ended by an officer",
    ),
    "appointment.scheduled": ("অ্যাপয়েন্টমেন্ট নির্ধারিত", "Appointment scheduled"),  # X3.3
    "appointment.changed": ("অ্যাপয়েন্টমেন্টের সময় বদল", "Appointment changed"),
    "appointment.cancelled": ("অ্যাপয়েন্টমেন্ট বাতিল", "Appointment cancelled"),
    "committee.round_opened": ("কমিটির পর্যায় খোলা হয়েছে", "Committee round opened"),  # X3.4
    "committee.decided": ("কমিটির সিদ্ধান্ত", "Committee decision"),
    "manufacturer.decided": (  # X5.2
        "প্রস্তুতকারক আবেদনের সিদ্ধান্ত",
        "Manufacturer application decided",
    ),
    "manufacturer.fee_due": ("প্রস্তুতকারক লাইসেন্স ফি বাকি", "Manufacturer licence fee due"),
    "manufacturer.awaiting_issue": (
        "প্রস্তুতকারক লাইসেন্স ইস্যুর অপেক্ষায়",
        "Manufacturer licence waiting for issue",
    ),
    "manufacturer.licence_issued": ("প্রস্তুতকারক লাইসেন্স ইস্যু", "Manufacturer licence issued"),
    "manufacturer.model_decided": ("মডেল আবেদনের সিদ্ধান্ত", "Model application decided"),  # X5.3
    "manufacturer.model_licensed": ("মডেল ও কোটা অনুমোদিত", "Model and quota approved"),
    "licence.expiring": ("লাইসেন্সের মেয়াদ শেষ হচ্ছে", "Licence ending soon"),  # X3.1
    "licence.expired": ("লাইসেন্সের মেয়াদ শেষ", "Licence expired"),
    "licence.suspended": ("লাইসেন্স স্থগিত", "Licence suspended"),
    "licence.reinstated": ("লাইসেন্স পুনর্বহাল", "Licence reinstated"),
    "licence.cancelled": ("লাইসেন্স বাতিল", "Licence cancelled"),
    # ---- X6.1: the driving licence (the learner permit)
    "driving.fee_due": ("শিক্ষানবিশ ফি পরিশোধের আহ্বান", "Learner permit fee due"),
    "driving.returned": ("শিক্ষানবিশ আবেদন ফেরত", "Learner permit application returned"),
    "driving.approved": ("শিক্ষানবিশ অনুমতিপত্র ইস্যু", "Learner permit issued"),
    "driving.exam_result": ("ড্রাইভিং পরীক্ষার ফলাফল", "Driving exam result"),  # X6.2
    # ---- X6.3: the driving licence (the fee and the licence itself)
    "driving.licence_fee_due": (
        "ড্রাইভিং লাইসেন্স ফি পরিশোধের আহ্বান",
        "Driving licence fee due",
    ),
    "driving.licence_issued": ("ড্রাইভিং লাইসেন্স ইস্যু", "Driving licence issued"),
    # ---- X7.1: the garage and charging point licence (the application and its verification)
    "garage.fee_due": ("গ্যারেজ লাইসেন্স ফি পরিশোধের আহ্বান", "Garage licence fee due"),
    "garage.returned": ("গ্যারেজ আবেদন ফেরত", "Garage application returned"),
    "garage.approved": ("গ্যারেজ আবেদন যাচাই সম্পন্ন", "Garage application verified"),
    # ---- X7.2: the licence fee and the licence itself
    "garage.licence_fee_due": (
        "গ্যারেজ লাইসেন্স ফি পরিশোধের আহ্বান",
        "Garage licence fee due",
    ),
    "garage.licence_issued": ("গ্যারেজ লাইসেন্স ইস্যু", "Garage licence issued"),
    # ---- X7.2: the expiry (the owner is told; the garage is hidden and its vehicles flagged)
    "garage.licence_expired": (
        "গ্যারেজ লাইসেন্সের মেয়াদ শেষ",
        "Garage licence expired",
    ),
    # ---------------------------------------------------------------- Reports (W11.1)
    "export.ready": ("রপ্তানি প্রস্তুত", "Export ready"),
    # ---- X8.2: the real SMS gateway refused our messages (the administrator is told)
    "sms.provider_fault": ("এসএমএস প্রদানকারী ত্রুটি", "SMS provider fault"),
    # ---- X13.1: a smart plate or chassis chip that looks cloned or tampered with (staff are told)
    "tag.clone_suspected": ("সন্দেহজনক নকল চিপ", "Cloned or fake chip suspected"),
    "tag.tamper_open": ("চিপের টেম্পার লুপ খোলা", "Chip tamper loop open"),
    # ---- X13.3: a plate that is not the registration's own (staff are told, never the owner)
    "plate.mismatch": ("প্লেট নিবন্ধনের সাথে মেলেনি", "Plate does not match the registration"),
    # ---- X13.5: a UHF reader flagged a vehicle or a tag (the police of that area are told)
    "watch.hit": ("রিডার একটি গাড়ি বা ট্যাগ চিহ্নিত করেছে", "A reader flagged a vehicle or a tag"),
}

# emitted for the audit trail and for other code; no message text is built from them
INTERNAL = frozenset(
    {
        "accident.status_changed",  # X4.2: refreshes the Blue Books
        "fitness.refused",
        "invoice.cancelled",
        "invoice.paid",
        "registration.documents_needed",
        "scan.recorded",
    }
)

# Files that emit an event whose code is a variable, not a literal, and the codes they can emit.
# The completeness test cannot read these from the source, so a new such file must be listed here
# (and its codes registered above) or the test fails.
DYNAMIC_EMITS: dict[str, frozenset[str]] = {
    "workflow/engine.py": frozenset({"task.sla_amber", "task.sla_breached"}),
    "police/services.py": frozenset(
        {
            "booking.requested",
            "booking.confirmed",
            "booking.rescheduled",
            "booking.cancelled",
            "booking.no_show",
        }
    ),
    "police/jobs.py": frozenset({"booking.reminder_day", "booking.reminder_soon"}),
    "licensing/committees.py": frozenset(  # X3.4
        {"committee.round_opened", "committee.decided"}
    ),
    "licensing/services.py": frozenset(  # the holder is told of a status change
        {"licence.suspended", "licence.reinstated", "licence.cancelled"}
    ),
    "licensing/appointments.py": frozenset(  # X3.3
        {"appointment.scheduled", "appointment.changed", "appointment.cancelled"}
    ),
    "compliance/services.py": frozenset({"fitness.revoked", "fitness.refused"}),
    "fleet/chassis_approval.py": frozenset({"chassis.batch_verified", "chassis.batch_reviewed"}),
    "enforcement/services.py": frozenset(  # case transitions (X1.3)
        {"enforcement.case_settled", "enforcement.case_forwarded", "enforcement.case_withdrawn"}
    ),
    "driving/notifications.py": frozenset(  # X6.1: the learner permit's own events
        {
            "driving.fee_due",
            "driving.returned",
            "driving.approved",
            "driving.exam_result",
            # X6.3: the driving licence's own two events
            "driving.licence_fee_due",
            "driving.licence_issued",
        }
    ),
    "garage/notifications.py": frozenset(  # X7.1: the garage application's own events
        {
            "garage.fee_due",
            "garage.returned",
            "garage.approved",
            # X7.2: the licence fee and the licence itself
            "garage.licence_fee_due",
            "garage.licence_issued",
        }
    ),
    "garage/expiry.py": frozenset(  # X7.2: the expiry of a garage or charging licence
        {
            "garage.licence_expired",
        }
    ),
    "notify/sms.py": frozenset(  # X8.2: the real gateway refused our messages
        {
            "sms.provider_fault",
        }
    ),
}
