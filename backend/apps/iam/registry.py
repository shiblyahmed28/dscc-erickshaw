"""The permission catalogue and the default roles, defined in code (docs/RBAC.md §3-4).

``seed_permissions`` upserts ``PERMISSIONS`` into ``iam_permission`` (codes removed here are
deactivated, never deleted); ``seed_roles`` creates ``DEFAULT_ROLES`` once (admin edits survive).
Adding a permission = add it here + RBAC.md §3 + a test using it. Bangla wording follows
docs/GLOSSARY.md and is reviewed by DSCC staff.
"""

from dataclasses import dataclass

from apps.core.settings_registry import SETTINGS_PERMISSIONS, module_of_permission

from .enums import PermissionKind

PAGE = PermissionKind.PAGE
ACTION = PermissionKind.ACTION
FIELD = PermissionKind.FIELD
REPORT = PermissionKind.REPORT


@dataclass(frozen=True)
class PermissionDef:
    code: str
    module: str
    kind: str
    name_bn: str
    name_en: str
    description_en: str = ""
    description_bn: str = ""


def _p(
    code: str, module: str, kind: str, bn: str, en: str, desc_en: str = "", desc_bn: str = ""
) -> PermissionDef:
    return PermissionDef(code, module, kind, bn, en, desc_en, desc_bn)


PERMISSIONS: tuple[PermissionDef, ...] = (
    # Dashboard & map
    _p("page.dashboard", "reports", PAGE, "ড্যাশবোর্ড", "Dashboard", "Open the main dashboard"),
    _p(
        "page.zone_dashboard",
        "reports",
        PAGE,
        "অঞ্চল ড্যাশবোর্ড",
        "Zone dashboard",
        "Open the zone-by-zone dashboard",
    ),
    _p("page.map", "reports", PAGE, "ম্যাপ ভিউ", "Map view", "Open the fleet map"),
    # Applications
    _p("page.applications", "registration", PAGE, "আবেদনসমূহ", "Applications", "List applications"),
    _p(
        "registration.handover",
        "registration",
        ACTION,
        "নথি হস্তান্তর",
        "Hand over the documents",
        "Start a handover, send the code to the owner, verify it and record what was handed over",
    ),
    _p(
        "application.change_garage",
        "registration",
        ACTION,
        "আবেদনের গ্যারেজ পরিবর্তন",
        "Change the garage of an application",
        "Choose another approved garage for an application under DSCC verification",
    ),
    _p(
        "application.create_counter",
        "registration",
        ACTION,
        "কাউন্টারে আবেদন গ্রহণ",
        "Create counter application",
        "Enter an application on behalf of an applicant",
    ),
    _p(
        "application.view",
        "registration",
        ACTION,
        "আবেদন দেখা",
        "View application",
        "Open one application",
    ),
    _p(
        "application.edit_draft",
        "registration",
        ACTION,
        "খসড়া আবেদন সম্পাদনা",
        "Edit draft application",
        "Change an application that is still a draft",
    ),
    _p(
        "application.verify_documents",
        "registration",
        ACTION,
        "নথি যাচাই",
        "Verify documents",
        "Mark submitted documents as verified",
    ),
    _p(
        "application.return",
        "registration",
        ACTION,
        "সংশোধনের জন্য ফেরত",
        "Return for correction",
        "Send an application back to the applicant",
    ),
    _p(
        "application.request_clarification",
        "registration",
        ACTION,
        "ব্যাখ্যা চাওয়া",
        "Request clarification",
        "Ask the applicant a question (pauses the deadline)",
    ),
    _p(
        "application.withdraw",
        "registration",
        ACTION,
        "আবেদন প্রত্যাহার",
        "Withdraw application",
        "Withdraw an application on the applicant's request",
    ),
    # Approvals
    _p(
        "page.approvals",
        "registration",
        PAGE,
        "আমার অনুমোদন",
        "My approvals",
        "Open the approval inbox",
    ),
    _p(
        "approval.act",
        "registration",
        ACTION,
        "অনুমোদন কার্যক্রম",
        "Act on approval tasks",
        "Approve, reject or return tasks assigned to the user's roles",
    ),
    _p(
        "approval.escalate",
        "registration",
        ACTION,
        "ঊর্ধ্বতনের কাছে পাঠান",
        "Escalate task",
        "Send a task to a higher authority",
    ),
    _p(
        "approval.reassign",
        "registration",
        ACTION,
        "কাজ পুনর্বণ্টন",
        "Reassign task",
        "Move a task to another user",
    ),
    _p(
        "approval.view_all",
        "registration",
        ACTION,
        "সব অনুমোদন কাজ দেখা",
        "View all approval tasks",
        "See tasks not assigned to the user",
    ),
    # Registration
    _p(
        "page.vehicles",
        "registration",
        PAGE,
        "ই-রিকশা প্রোফাইল",
        "E-rickshaw profiles",
        "List registrations",
    ),
    _p(
        "registration.approve_final",
        "registration",
        ACTION,
        "চূড়ান্ত অনুমোদন",
        "Final approval",
        "Take the final decision on an application",
    ),
    _p(
        "registration.reject",
        "registration",
        ACTION,
        "নিবন্ধন প্রত্যাখ্যান",
        "Reject registration",
        "Reject an application with a reason",
    ),
    _p(
        "registration.issue_documents",
        "registration",
        ACTION,
        "নথি ইস্যু",
        "Issue documents",
        "Issue the registration certificate and Blue Book",
    ),
    _p(
        "registration.suspend",
        "registration",
        ACTION,
        "নিবন্ধন স্থগিত",
        "Suspend registration",
        "Suspend a registration",
    ),
    _p(
        "registration.suspend_for_case",
        "registration",
        ACTION,
        "মামলার কারণে নিবন্ধন স্থগিত",
        "Suspend registration for a case",
        "Suspend a registration because of an enforcement case, linking the case (X1.3)",
    ),
    _p(
        "registration.cancel",
        "registration",
        ACTION,
        "নিবন্ধন বাতিল",
        "Cancel registration",
        "Cancel a registration",
    ),
    _p(
        "registration.transfer",
        "registration",
        ACTION,
        "মালিকানা হস্তান্তর",
        "Transfer ownership",
        "Record a change of owner",
    ),
    _p(
        "registration.print_plate",
        "registration",
        ACTION,
        "নম্বর প্লেট প্রিন্ট",
        "Print plate",
        "Print or reprint the number plate",
    ),
    _p(
        "registration.print_card",
        "registration",
        ACTION,
        "রেজিস্ট্রেশন কার্ড প্রিন্ট",
        "Print registration card",
        "Print or reprint the owner's registration card",
    ),
    _p(
        "card.reprint_defect",
        "registration",
        ACTION,
        "ত্রুটিপূর্ণ কার্ড পুনর্মুদ্রণ",
        "Re-print a defective card",
        "Re-print the current cycle's card without a new fee invoice (a reason is required)",
    ),
    _p(
        "settings.card_manage",
        "registration",
        ACTION,
        "কার্ডের সেটিংস",
        "Manage the registration card",
        "Change the card colour, size, dates and the rules text printed on its back",
    ),
    # Person
    _p("page.owners", "registration", PAGE, "মালিক প্রোফাইল", "Owner profiles", "List owners"),
    _p("page.drivers", "registration", PAGE, "চালক প্রোফাইল", "Driver profiles", "List drivers"),
    _p(
        "person.create",
        "registration",
        ACTION,
        "ব্যক্তি তৈরি",
        "Create person",
        "Add an owner or driver",
    ),
    _p(
        "person.edit", "registration", ACTION, "ব্যক্তি সম্পাদনা", "Edit person", "Change person details"
    ),
    _p(
        "person.verify_nid",
        "registration",
        ACTION,
        "এনআইডি যাচাই",
        "Verify NID",
        "Confirm a person's NID against the document",
    ),
    _p(
        "person.nid_verify",
        "registration",
        ACTION,
        "এনআইডি সেবায় যাচাই",
        "Check NID with the NID service",
        "Press Verify NID: compare a person's NID, names and date of birth with the NID service "
        "(advisory, never blocks)",
    ),
    _p(
        "profile.view_via_qr",
        "registration",
        ACTION,
        "কিউআর থেকে প্রোফাইল দেখা",
        "Open profiles from a QR code",
        "Scan a plate or card QR and land on the vehicle or owner profile",
    ),
    _p(
        "document.view",
        "registration",
        ACTION,
        "নথি ও ছবি দেখা",
        "View documents and photos",
        "Open uploaded documents and photos inline (any zone, read only)",
    ),
    _p(
        "driver.apply_licence",
        "driving",
        ACTION,
        "চালক লাইসেন্সের আবেদন",
        "Apply for a driver licence",
        "File a driver licence application for a driver",
    ),
    _p(
        "driver.issue_card",
        "driving",
        ACTION,
        "চালক পরিচয়পত্র ইস্যু",
        "Issue driver card",
        "Issue the driver ID card",
    ),
    # B-045: the examiner's list; the garage inspector sets appointments too and must not see it
    _p(
        "page.driving_exam",
        "driving",
        PAGE,
        "ড্রাইভিং পরীক্ষা",
        "Driving exam",
        "Open the driving examiner's list and score sheets",
        "ড্রাইভিং পরীক্ষকের তালিকা ও নম্বরপত্র খোলা",
    ),
    # Garage
    _p("page.garages", "garage", PAGE, "গ্যারেজ ও চার্জিং", "Garages & charging", "List garages"),
    _p(
        "garage.manage",
        "garage",
        ACTION,
        "গ্যারেজ ব্যবস্থাপনা",
        "Manage garages",
        "Create and edit garages",
    ),
    # Police dashboard and map (W6.3)
    _p(
        "page.police_dashboard",
        "police_fitness",
        PAGE,
        "পুলিশ ড্যাশবোর্ড ও মানচিত্র",
        "Police dashboard and map",
        "Counts of bookings, inspections, countersigns and fitness by police division, and the map",
    ),
    # Police divisions and inspection booking (W6.1)
    _p(
        "page.police_bookings",
        "police_fitness",
        PAGE,
        "পরিদর্শনের বুকিং",
        "Inspection bookings",
        "List the inspection bookings of the division",
    ),
    _p(
        "booking.manage",
        "police_fitness",
        ACTION,
        "বুকিং ব্যবস্থাপনা",
        "Manage bookings",
        "Confirm, move, cancel and mark no-show of inspection bookings",
    ),
    _p(
        "slot.manage",
        "police_fitness",
        ACTION,
        "সময়সূচি প্রকাশ",
        "Publish slots",
        "Publish and close inspection slots",
    ),
    _p(
        "division.manage",
        "police_fitness",
        ACTION,
        "বিভাগ ও স্থান ব্যবস্থাপনা",
        "Manage divisions and places",
        "Edit police divisions, the ward map and inspection places",
    ),
    # Fitness
    _p(
        "page.fitness",
        "police_fitness",
        PAGE,
        "ফিটনেস পরিদর্শন",
        "Fitness inspections",
        "List inspections",
    ),
    _p(
        "inspection.record",
        "police_fitness",
        ACTION,
        "পরিদর্শন নথিভুক্তি",
        "Record inspection",
        "Record the result of a fitness inspection",
    ),
    _p(
        "fitness.countersign",
        "police_fitness",
        ACTION,
        "ফিটনেস প্রতিস্বাক্ষর",
        "Countersign fitness",
        "Traffic Division countersignature",
    ),
    # Finance
    _p("page.revenue", "finance", PAGE, "ফি ও রাজস্ব", "Fees & revenue", "Open revenue pages"),
    _p("invoice.create", "finance", ACTION, "চালান তৈরি", "Create invoice", "Raise an invoice"),
    _p(
        "invoice.cancel",
        "finance",
        ACTION,
        "চালান বাতিল",
        "Cancel invoice",
        "Cancel an unpaid invoice",
    ),
    _p(
        "payment.record_counter",
        "finance",
        ACTION,
        "কাউন্টারে পরিশোধ গ্রহণ",
        "Record counter payment",
        "Record a cash or bank payment at the counter",
    ),
    _p(
        "form.mark_legacy_paid",
        "registration",
        ACTION,
        "কাগজের ফরম পরিশোধিত চিহ্নিত করা",
        "Mark a legacy paper form as paid",
        "Issue an application number for a paper form sold before the system, with a remark; "
        "flagged FORM_FEE_OUTSIDE_SYSTEM (W5.2)",
    ),
    _p(
        "payment.record_dscc",
        "finance",
        ACTION,
        "ডিএসসিসির ফি কাউন্টারে গ্রহণ",
        "Record DSCC payments",
        "Record counter and pay-order payments of DSCC's own fees (W3.1)",
    ),
    _p(
        "payment.record_police",
        "finance",
        ACTION,
        "সরকারি কোষাগারের ফি গ্রহণ",
        "Record treasury payments",
        "Record counter and pay-order payments of the fees the Government treasury receives (W3.1)",
    ),
    _p(
        "payment.reverse",
        "finance",
        ACTION,
        "পরিশোধ বাতিল",
        "Reverse payment",
        "Reverse a recorded payment",
    ),
    _p(
        "reconciliation.manage",
        "finance",
        ACTION,
        "মিলকরণ",
        "Manage reconciliation",
        "Match payments with bank statements",
    ),
    _p(
        "finance.refund_decide",
        "finance",
        ACTION,
        "ফেরত সিদ্ধান্ত",
        "Decide refunds",
        "Approve or reject refund requests",
    ),
    _p("cycle.waive", "finance", ACTION, "ফি মওকুফ", "Waive fee cycle", "Waive a renewal fee cycle"),
    # Licences (X3.1): the shared licence record of every module
    _p(
        "page.licences",
        "licensing",
        PAGE,
        "লাইসেন্সসমূহ",
        "Licences",
        "Open the licence list and licence profiles (history, PDF, QR)",
        "লাইসেন্সের তালিকা ও প্রোফাইল (ইতিহাস, পিডিএফ, কিউআর) দেখা",
    ),
    _p(
        "licence.suspend",
        "licensing",
        ACTION,
        "লাইসেন্স স্থগিত",
        "Suspend a licence",
        "Suspend an active licence, with a reason",
        "কারণসহ চালু লাইসেন্স স্থগিত করা",
    ),
    _p(
        "licence.reinstate",
        "licensing",
        ACTION,
        "লাইসেন্স পুনর্বহাল",
        "Reinstate a licence",
        "Reinstate a suspended licence, with a reason",
        "কারণসহ স্থগিত লাইসেন্স পুনর্বহাল করা",
    ),
    _p(
        "licence.cancel",
        "licensing",
        ACTION,
        "লাইসেন্স বাতিল",
        "Cancel a licence",
        "Cancel a licence for good, with a reason",
        "কারণসহ লাইসেন্স স্থায়ীভাবে বাতিল করা",
    ),
    # X5.1: the BUET-approved speedometer master (a manufacturer application picks from it)
    _p(
        "page.speedometers",
        "manufacturer",
        PAGE,
        "বুয়েট অনুমোদিত স্পিডোমিটার",
        "BUET-approved speedometers",
        "Open the list of BUET-approved speedometers and their certificates",
        "বুয়েট অনুমোদিত স্পিডোমিটারের তালিকা ও সনদ দেখা",
    ),
    _p(
        "speedometer.manage",
        "manufacturer",
        ACTION,
        "স্পিডোমিটার তালিকা পরিচালনা",
        "Manage speedometers",
        "Add, change and switch off BUET-approved speedometers",
        "বুয়েট অনুমোদিত স্পিডোমিটার যোগ, পরিবর্তন ও বন্ধ করা",
    ),
    _p(  # X5.2
        "manufacturer.issue_licence",
        "manufacturer",
        ACTION,
        "প্রস্তুতকারক লাইসেন্স ইস্যু",
        "Issue a manufacturer licence",
        "Issue an approved, paid manufacturer licence and the company login",
        "অনুমোদিত ও ফি পরিশোধিত প্রস্তুতকারক লাইসেন্স ও প্রতিষ্ঠানের লগইন ইস্যু",
    ),
    # X3.3: appointments (exams and visits) and scored checklists
    _p(
        "page.appointments",
        "licensing",
        PAGE,
        "অ্যাপয়েন্টমেন্ট",
        "Appointments",
        "Open my appointments and those of applications",
        "নিজের এবং আবেদনের অ্যাপয়েন্টমেন্ট দেখা",
    ),
    _p(
        "appointment.schedule",
        "licensing",
        ACTION,
        "অ্যাপয়েন্টমেন্ট নির্ধারণ",
        "Schedule appointments",
        "Set, move, cancel and close exams and visits of an application",
        "আবেদনের পরীক্ষা ও পরিদর্শনের সময় নির্ধারণ, বদল, বাতিল ও সমাপ্তি",
    ),
    _p(
        "appointment.manage_places",
        "licensing",
        ACTION,
        "অ্যাপয়েন্টমেন্টের স্থান ও সময়সূচি",
        "Manage appointment places and slots",
        "Add places and publish or close time slots",
        "স্থান যোগ করা এবং সময়সূচি প্রকাশ বা বন্ধ করা",
    ),
    _p(
        "page.checklists",
        "licensing",
        PAGE,
        "চেকলিস্ট",
        "Checklists",
        "Open filled checklists and their PDF",
        "পূরণ করা চেকলিস্ট ও পিডিএফ দেখা",
    ),
    _p(
        "checklist.fill",
        "licensing",
        ACTION,
        "চেকলিস্ট পূরণ",
        "Fill checklists",
        "Fill and sign a scored checklist for an application",
        "আবেদনের স্কোরযুক্ত চেকলিস্ট পূরণ ও স্বাক্ষর",
    ),
    _p(
        "checklist.manage_templates",
        "licensing",
        ACTION,
        "চেকলিস্টের নমুনা সম্পাদনা",
        "Edit checklist templates",
        "Publish a new version of a checklist template",
        "চেকলিস্ট নমুনার নতুন সংস্করণ প্রকাশ",
    ),
    # X3.4: licence committees
    _p(
        "page.committee",
        "licensing",
        PAGE,
        "কমিটির কাজ",
        "Committee work",
        "Open the rounds of my committees and their applications",
        "নিজের কমিটির পর্যায় ও আবেদন দেখা",
    ),
    _p(
        "committee.vote",
        "licensing",
        ACTION,
        "কমিটিতে ভোট",
        "Vote in a committee",
        "Vote approve, reject or return in a round of my committee",
        "নিজের কমিটির পর্যায়ে অনুমোদন, প্রত্যাখ্যান বা ফেরতের ভোট",
    ),
    _p(
        "committee.decide",
        "licensing",
        ACTION,
        "কমিটির সিদ্ধান্ত",
        "Record the committee decision",
        "As chair, decide a round once the quorum is met",
        "সভাপতি হিসেবে কোরাম পূরণ হলে সিদ্ধান্ত দেওয়া",
    ),
    _p(
        "committee.secretary",
        "licensing",
        ACTION,
        "সদস্য সচিবের কাজ",
        "Member-secretary work",
        "As member-secretary, set the factory visit, attach minutes files and close a round",
        "সদস্য সচিব হিসেবে কারখানা পরিদর্শন নির্ধারণ, সভার নথি সংযুক্তি ও পর্যায় বন্ধ করা",
    ),
    _p(
        "committee.manage",
        "licensing",
        ACTION,
        "কমিটি গঠন",
        "Form committees",
        "Create committees and assign their chair, member-secretary and members",
        "কমিটি তৈরি এবং সভাপতি, সদস্য সচিব ও সদস্য নিয়োগ",
    ),
    # Enforcement
    _p(
        "page.enforcement",
        "enforcement",
        PAGE,
        "মাঠ যাচাই ও আইন প্রয়োগ",
        "Field & enforcement",
        "Open enforcement pages",
    ),
    _p(
        "scan.perform",
        "enforcement",
        ACTION,
        "কিউআর স্ক্যান",
        "Scan QR",
        "Scan a plate QR code in the field",
    ),
    _p(
        "violation.record",
        "enforcement",
        ACTION,
        "অপরাধ নথিভুক্তি",
        "Record violation",
        "Record an observed violation",
    ),
    _p(
        "case.manage", "enforcement", ACTION, "মামলা ব্যবস্থাপনা", "Manage cases", "Open and update cases"
    ),
    _p(
        "case.view",
        "enforcement",
        ACTION,
        "মামলা দেখা",
        "View cases",
        "Read cases, accidents and their evidence without changing them (X1.3, X4.2)",
    ),
    _p(
        "appeal.decide",
        "registration",
        ACTION,
        "আপিল নিষ্পত্তি",
        "Decide appeals",
        "Decide an appeal",
    ),
    # Reports
    _p("page.reports", "reports", PAGE, "রিপোর্ট", "Reports", "Open the reports page"),
    _p(
        "report.operations",
        "reports",
        REPORT,
        "পরিচালন রিপোর্ট",
        "Operations reports",
        "Run fleet and zone reports",
    ),
    _p(
        "report.revenue", "reports", REPORT, "রাজস্ব রিপোর্ট", "Revenue reports", "Run revenue reports"
    ),
    _p(
        "report.export",
        "reports",
        REPORT,
        "রিপোর্ট এক্সপোর্ট",
        "Export reports",
        "Download reports as files",
    ),
    _p(
        "report.schedule",
        "reports",
        REPORT,
        "রিপোর্ট নির্ধারণ",
        "Schedule reports",
        "Set up recurring reports",
    ),
    # Notifications
    _p(
        "notification.templates_manage",
        "administration",
        ACTION,
        "বিজ্ঞপ্তি টেমপ্লেট",
        "Manage notification templates",
        "Edit message templates",
    ),
    _p(
        "notification.manage",
        "administration",
        ACTION,
        "বিজ্ঞপ্তি ম্যাট্রিক্স",
        "Manage the notification matrix",
        "Choose who is told about each event and through which channel",
    ),
    _p(
        "notification.log_view",
        "administration",
        ACTION,
        "বিজ্ঞপ্তি লগ",
        "View notification log",
        "See sent messages",
    ),
    _p(
        "notification.sms_log_view",
        "administration",
        ACTION,
        "এসএমএস লগ",
        "View the SMS log",
        "See the text messages that were sent, and why one did not go out",
    ),
    # Admin
    _p("page.users", "administration", PAGE, "ব্যবহারকারী", "Users", "Open the user list"),
    # X9.3: the citizen accounts made at /citizen/ (sign-up or counter)
    _p(
        "page.citizen_accounts",
        "administration",
        PAGE,
        "নাগরিক অ্যাকাউন্ট",
        "Citizen accounts",
        "Find a citizen account and see everything linked to it",
    ),
    _p(
        "citizen_account.edit_profile",
        "administration",
        ACTION,
        "নাগরিকের ব্যক্তিগত তথ্য সম্পাদনা",
        "Edit a citizen's personal details",
        "Change the name, address and date of birth of a citizen account",
    ),
    _p(
        "citizen_account.edit_login",
        "administration",
        ACTION,
        "নাগরিকের লগইন তথ্য পরিবর্তন",
        "Change a citizen's login details",
        "Change the mobile, e-mail or username a citizen signs in with",
    ),
    _p(
        "citizen_account.reset_password",
        "administration",
        ACTION,
        "নাগরিকের পাসওয়ার্ড রিসেট লিংক পাঠানো",
        "Send a citizen a password reset link",
        "Send the one-time link by SMS or e-mail",
    ),
    _p(
        "citizen_account.set_password",
        "administration",
        ACTION,
        "নাগরিকের অস্থায়ী পাসওয়ার্ড নির্ধারণ",
        "Set a citizen's temporary password",
        "Set a temporary password that the citizen must change at the next sign-in",
    ),
    _p(
        "citizen_account.lock",
        "administration",
        ACTION,
        "নাগরিক অ্যাকাউন্ট লক ও আনলক",
        "Lock and unlock a citizen account",
        "Block or restore a citizen's sign-in, with a reason",
    ),
    _p(
        "citizen_account.logout",
        "administration",
        ACTION,
        "নাগরিকের সব সেশন বন্ধ",
        "Sign a citizen out everywhere",
        "End every open session of a citizen account",
    ),
    _p(
        "citizen_account.relink",
        "administration",
        ACTION,
        "নাগরিক অ্যাকাউন্ট অন্য ব্যক্তির সাথে যুক্ত করা",
        "Link a citizen account to another person",
        "Move the account to another person record, with a reason",
    ),
    _p(
        "user.manage",
        "administration",
        ACTION,
        "ব্যবহারকারী ব্যবস্থাপনা",
        "Manage users",
        "Create, edit, enable and disable users",
    ),
    _p(
        "user.reset_password",
        "administration",
        ACTION,
        "পাসওয়ার্ড রিসেট",
        "Reset password",
        "Reset a user's password or resend the setup email",
    ),
    _p(
        "org.user_manage",
        "administration",
        ACTION,
        "প্রতিষ্ঠানের ব্যবহারকারী ব্যবস্থাপনা",
        "Manage the organisation's users",
        "Create and edit the users of your own organisation and give them roles of its kind",
    ),
    _p(
        "org.manage",
        "administration",
        ACTION,
        "প্রতিষ্ঠান ব্যবস্থাপনা",
        "Manage organisations",
        "Create and edit organisations (the super administrator only)",
    ),
    _p(
        "page.roles",
        "administration",
        PAGE,
        "রোল ও অনুমতি",
        "Roles & permissions",
        "Open the role list",
    ),
    _p(
        "role.manage",
        "administration",
        ACTION,
        "রোল ব্যবস্থাপনা",
        "Manage roles",
        "Create roles and change their permissions",
    ),
    _p(
        "page.settings",
        "administration",
        PAGE,
        "সেটিংস ও নিয়ম",
        "Settings & rules",
        "Open the settings area",
    ),
    _p(
        "settings.rules_manage",
        "administration",
        ACTION,
        "নিয়ম ব্যবস্থাপনা",
        "Manage rules",
        "Change regulatory rule values",
    ),
    _p("settings.fees_manage", "finance", ACTION, "ফি ব্যবস্থাপনা", "Manage fees", "Change fee tables"),
    _p(
        "settings.geo_manage",
        "administration",
        ACTION,
        "ভূগোল ও অফিস ব্যবস্থাপনা",
        "Manage geography & offices",
        "Edit zones, wards, routes and offices",
    ),
    _p(
        "geo.area_manage",
        "administration",
        ACTION,
        "এলাকা (মহল্লা) ব্যবস্থাপনা",
        "Manage areas (mahallas)",
        "Edit the area list of each ward, import areas, override an area's colour zone",
    ),
    _p(
        "geo.area_add_unlisted",
        "administration",
        ACTION,
        "তালিকাবহির্ভূত এলাকা যোগ",
        "Add unlisted areas",
        "Add an area an applicant typed under Other to the ward's list",
    ),
    _p(
        "staff.edit_own_profile",
        "administration",
        ACTION,
        "নিজের প্রোফাইল সম্পাদনা",
        "Edit own profile",
        "Change your own mobile, email, address, emergency contact and photo",
    ),
    _p(
        "staff.manage_profiles",
        "administration",
        ACTION,
        "কর্মকর্তার প্রোফাইল ব্যবস্থাপনা",
        "Manage staff profiles",
        "Edit every staff profile, postings and signatures",
    ),
    _p(
        "appearance.manage",
        "administration",
        ACTION,  # an ACTION, not a PAGE: it writes drafts, so the read-only auditor must not get it
        "চেহারা ও রং",
        "Appearance and colours",
        "Open the appearance editor and keep drafts of a style's colours, fonts and corners",
    ),
    _p(
        "appearance.publish",
        "administration",
        ACTION,
        "চেহারা প্রকাশ",
        "Publish an appearance",
        "Make a drafted look the one every user of that style sees",
    ),
    _p(
        "homepage.manage",
        "administration",
        ACTION,  # writes the draft, so the read-only auditor must not get it (as appearance.manage)
        "হোমপেজ ব্যবস্থাপনা",
        "Homepage management",
        "Edit the public homepage's pages, blocks, media and notices as a draft, and preview it",
    ),
    _p(
        "homepage.publish",
        "administration",
        ACTION,
        "হোমপেজ প্রকাশ",
        "Publish the homepage",
        "Make the drafted homepage live, and restore an earlier version into the draft",
    ),
    _p(
        "settings.signatory_manage",
        "administration",
        ACTION,
        "স্বাক্ষরকারী নির্ধারণ",
        "Manage signatories",
        "Choose whose signature prints on plates, cards and Mushak-6.3",
    ),
    _p(
        "settings.policies_manage",
        "administration",
        ACTION,
        "অনুমোদন নীতি ব্যবস্থাপনা",
        "Manage approval policies",
        "Edit approval chains",
    ),
    _p("page.audit", "administration", PAGE, "অডিট লগ", "Audit log", "Open the audit log page"),
    _p(
        "audit.view",
        "administration",
        ACTION,
        "অডিট লগ দেখা",
        "View audit data",
        "Read audit and login history records",
    ),
    # Assistant
    _p(
        "assistant.use",
        "administration",
        ACTION,
        "সহকারী ব্যবহার",
        "Use assistant",
        "Ask the help assistant (rules and the question bank; no AI model)",
    ),
    _p(
        "assistant.view_log",
        "administration",
        ACTION,
        "সহায়কের প্রশ্নের লগ",
        "View the assistant's unanswered questions",
        "See the questions the help assistant could not answer, to improve the question bank",
    ),
    # Fleet masters & vehicles
    _p(
        "vehicle.manage",
        "registration",
        ACTION,
        "যানবাহন ব্যবস্থাপনা",
        "Manage vehicles",
        "Create and edit vehicle records",
    ),
    _p(
        "settings.fleet_masters_manage",
        "manufacturer",
        ACTION,
        "যানবাহন মাস্টার ডেটা",
        "Manage fleet masters",
        "Edit makes, models and other vehicle lists",
    ),
    _p(
        "finance.mushak_view",
        "finance",
        ACTION,
        "মূসক-৬.৩ রেজিস্টার দেখা",
        "View the Mushak-6.3 register",
        "List Mushak-6.3 tax invoices, open their PDFs, see the VAT summary and export them",
    ),
    _p(
        "finance.mushak_cancel",
        "finance",
        ACTION,
        "মূসক-৬.৩ বাতিল",
        "Cancel a Mushak-6.3",
        "Cancel a Mushak-6.3 with a reason (the serial stays in the sequence)",
    ),
    _p(
        "finance.tax_manage",
        "finance",
        ACTION,
        "ভ্যাট ও কর ব্যবস্থাপনা",
        "Manage VAT and tax",
        "Change the VAT and tax rates, labels and the fee types they apply to",
    ),
    _p(
        "settings.number_format_manage",
        "registration",
        ACTION,
        "নিবন্ধন নম্বরের ফরম্যাট",
        "Manage the registration number format",
        "Change how registration and plate numbers are built (prefix, zone part, separator)",
    ),
    _p(
        "settings.plate_manage",
        "registration",
        ACTION,
        "প্লেটের সেটিংস",
        "Manage the licence plate layout",
        "Change the plate background colour, size, label and the dates printed on it",
    ),
    _p(
        "chassis.view",
        "manufacturer",
        ACTION,
        "চেসিস তথ্য দেখা",
        "View chassis information",
        "Open the chassis master (manufacturers' chassis, motors and batteries)",
    ),
    _p(
        "chassis.manage",
        "manufacturer",
        ACTION,
        "চেসিস তথ্য ব্যবস্থাপনা",
        "Manage chassis information",
        "Add, edit, block and unblock chassis records and their photos",
    ),
    _p(
        "page.manufacturer",
        "manufacturer",
        PAGE,
        "প্রস্তুতকারক পোর্টাল",
        "Manufacturer portal",
        "Open the manufacturer's own models, chassis and batches",
    ),
    _p(
        "manufacturer.chassis_manage",
        "manufacturer",
        ACTION,
        "চেসিস তৈরি ও জমা",
        "Prepare and submit chassis",
        "Add chassis, import a list with pictures and submit it for approval",
    ),
    _p(
        "manufacturer.apply",
        "manufacturer",
        ACTION,
        "লাইসেন্স নবায়ন, মডেল ও কোটার আবেদন",
        "Apply for renewal, models and quota",
        "Start, pay and submit the company's licence renewal, a new model or a larger quota",
    ),
    _p(
        "page.chassis_review",
        "manufacturer",
        PAGE,
        "চেসিস যাচাই ও অনুমোদন",
        "Chassis review",
        "Open the manufacturers' submitted chassis for verification or approval",
    ),
    _p(
        "chassis.verify",
        "manufacturer",
        ACTION,
        "চেসিস যাচাই",
        "Verify submitted chassis",
        "Mark a manufacturer's chassis Verified, Returned or Rejected (first step)",
    ),
    _p(
        "chassis.approve",
        "manufacturer",
        ACTION,
        "চেসিস অনুমোদন",
        "Approve verified chassis",
        "Approve or disapprove verified chassis (final step); approved ones show in Form-1",
    ),
    _p(
        "chassis.unfreeze",
        "manufacturer",
        ACTION,
        "স্থগিত চেসিস চালু করা",
        "Unfreeze a chassis",
        "Lift the freeze of a chassis after repeated failed checks or a duplicate number",
    ),
    _p(
        "manufacturer.sales",
        "manufacturer",
        ACTION,
        "চেসিস বিক্রয় লেখা",
        "Record chassis sales",
        "Record a sale, make a new sale code and reprint the sale invoice",
    ),
    _p(
        "chassis.import",
        "manufacturer",
        ACTION,
        "চেসিস তালিকা আমদানি",
        "Import chassis lists",
        "Import a manufacturer's Excel list and roll an import back",
    ),
    # Accidents
    _p(
        "accident.record",
        "enforcement",
        ACTION,
        "দুর্ঘটনা নথিভুক্তি",
        "Record accident",
        "Record an accident",
    ),
    _p(
        "accident.manage",
        "enforcement",
        ACTION,
        "দুর্ঘটনার তদন্ত ও নিষ্পত্তি",
        "Manage accidents",
        "Move an accident record: under investigation, then closed or forwarded to court",
    ),
    # Data import
    _p("data.import", "administration", ACTION, "ডেটা আমদানি", "Import data", "Bulk-import records"),
    # GPS (optional)
    _p(
        "gps.view_live",
        "enforcement",
        ACTION,
        "লাইভ অবস্থান দেখা",
        "View live GPS",
        "See live vehicle positions",
    ),
    _p(
        "gps.view_tracks",
        "enforcement",
        ACTION,
        "যাত্রাপথ দেখা",
        "View GPS tracks",
        "See historical tracks (audited)",
    ),
    _p(
        "gps.manage_devices",
        "administration",
        ACTION,
        "জিপিএস ডিভাইস ব্যবস্থাপনা",
        "Manage GPS devices",
        "Register and retire devices",
    ),
    # Inter-CC sharing
    _p(
        "intercc.manage",
        "administration",
        ACTION,
        "আন্তঃসিটি কর্পোরেশন আদান-প্রদান",
        "Manage inter-CC exchange",
        "Exchange registry data with other city corporations",
    ),
    # Files (added in P1.2 for the P1.1 upload endpoint)
    _p(
        "file.upload",
        "administration",
        ACTION,
        "ফাইল আপলোড",
        "Upload files",
        "Upload documents and photos",
    ),
)

# X13.1: smart plates and chassis chips. The registry of tags is administration; what an inspector
# does with a chip (X13.2) and a plate desk with a plate (X13.3) gets its own permissions there.
PERMISSIONS = (
    *PERMISSIONS,
    _p(
        "tags.view",
        "administration",
        ACTION,
        "ট্যাগ ও চিপ তালিকা",
        "Tags and chips",
        "Open the batches, tags and events of the smart plates and chassis chips",
    ),
    _p(
        "tags.manage_batches",
        "administration",
        ACTION,
        "চিপের ব্যাচ ব্যবস্থাপনা",
        "Manage chip batches",
        "Order a batch, make the encoding file for the supplier and import the supplier's manifest",
    ),
    _p(
        "tags.block",
        "administration",
        ACTION,
        "চিপ আটকানো ও ছাড়া",
        "Block and unblock a tag",
        "Block a tag, or unblock it, with a reason",
    ),
    _p(
        "tags.verify",
        "administration",
        ACTION,
        "চিপ যাচাই",
        "Check a tag",
        "Check what a chip or plate said when it was tapped or read; the check is recorded",
    ),
    # X13.2: the chassis chips of the manufacturers
    _p(
        "tags.allocate",
        "manufacturer",
        ACTION,
        "চেসিস চিপ বরাদ্দ",
        "Issue chassis chips",
        "Allocate chassis chips to a manufacturer within a model's quota, hand them over and "
        "decide replacement requests",
    ),
    # X13.3: the plate desk
    _p(
        "tags.plate_desk",
        "registration",
        ACTION,
        "স্মার্ট প্লেট ডেস্ক",
        "Smart plate desk",
        "Order a smart plate's tags, bind them when the plate arrives and run the three-way "
        "check when it is fitted",
    ),
    _p(
        "tags.install",
        "manufacturer",
        ACTION,
        "চেসিস চিপ লাগানো",
        "Install chassis chips",
        "Receive the allocation, install a chip on a chassis and ask for a replacement (the "
        "manufacturer's own chips only)",
    ),
    # X13.4: the UHF readers and the police watch list
    _p(
        "tags.manage_readers",
        "administration",
        ACTION,
        "ইউএইচএফ রিডার ব্যবস্থাপনা",
        "Manage UHF readers",
        "Register a handheld or fixed UHF reader, rotate its credential, disable or enable it",
    ),
    _p(
        "page.watch",
        "enforcement",
        PAGE,
        "নজরদারির তালিকা",
        "Watch list",
        "See the vehicles and tags the readers flagged, with the map, inside your area",
    ),
    _p(
        "watch.manage",
        "enforcement",
        ACTION,
        "নজরদারির ঘটনা নিষ্পত্তি",
        "Act on watch events",
        "Acknowledge or dismiss a watch event, or take it to a case",
    ),
)

# RD1.1: DSCC Ride (rideapp/docs/RIDE_SPEC.md §9). ``ride.settings.edit`` of the spec is the
# settings group's own permission, ``settings.dscc.ride`` (ADR-RD-05); it also covers landmarks
# and areas.
# The pages of monitoring, drivers, riders, complaints and reports come with RD1.2 to RD1.5.
PERMISSIONS = (
    *PERMISSIONS,
    _p(
        "ride.view",
        "ride",
        ACTION,
        "যাত্রার তথ্য দেখা",
        "See the ride records",
        "See the tariff, landmarks and areas; the trips, drivers and riders",
    ),
    _p(
        "ride.monitor",
        "ride",
        ACTION,
        "চলমান যাত্রা ও জরুরি সংকেত",
        "Watch the live map",
        "The live map of drivers and trips, and the emergency alerts",
    ),
    _p(
        "ride.manage_drivers",
        "ride",
        ACTION,
        "যাত্রার চালক ব্যবস্থাপনা",
        "Manage ride drivers",
        "Approve, suspend and unlink the drivers of e-rickshaw rides",
    ),
    _p(
        "ride.manage_riders",
        "ride",
        ACTION,
        "যাত্রী আটকানো ও ছাড়া",
        "Block riders",
        "Block and unblock a rider, with a reason",
    ),
    _p(
        "ride.tariff.edit",
        "ride",
        ACTION,
        "ভাড়ার তালিকার খসড়া",
        "Write the ride tariff",
        "Write and change a draft of the ride tariff",
    ),
    _p(
        "ride.tariff.approve",
        "ride",
        ACTION,
        "ভাড়ার তালিকা অনুমোদন",
        "Approve the ride tariff",
        "Approve a draft of the ride tariff, so that it comes into force",
    ),
    _p(
        "ride.complaints",
        "ride",
        ACTION,
        "যাত্রার অভিযোগ",
        "Ride complaints",
        "Read and settle the complaints about trips",
    ),
    _p(
        "ride.reports",
        "ride",
        ACTION,
        "যাত্রার প্রতিবেদন",
        "Ride reports",
        "Read and export the reports about trips",
    ),
)

# W1.2: one permission per settings group (settings.dscc.<group>, settings.police.<group>) and one
# for the system settings; the registry in core.settings_registry names them
_SETTINGS_NAMES: dict[str, tuple[str, str]] = {
    "settings.dscc.registration": ("ডিএসসিসি নিবন্ধন সেটিংস", "DSCC registration settings"),
    "settings.dscc.citizen": ("ডিএসসিসি নাগরিক সেটিংস", "DSCC citizen visibility settings"),
    "settings.dscc.licence": ("লাইসেন্স সেটিংস", "Licence settings"),
    "settings.dscc.garage": ("গ্যারেজ সেটিংস", "Garage settings"),
    "settings.dscc.city": ("শহরের পরিচয় সেটিংস", "City identity settings"),
    "settings.dscc.appearance": ("চেহারা ও রং সেটিংস", "Appearance settings"),
    "settings.dscc.nid_limits": ("এনআইডি-প্রতি সীমার সেটিংস", "Per-NID limit settings"),
    "settings.dscc.driving": ("ড্রাইভিং লাইসেন্স সেটিংস", "Driving licence settings"),
    "settings.dscc.tags": ("স্মার্ট প্লেট ও চিপ সেটিংস", "Smart plate and chip settings"),
    "settings.dscc.ride": ("ই-রিকশা যাত্রার সেটিংস", "E-rickshaw ride settings"),
    "settings.dscc.chassis": ("চেসিস সেটিংস", "Chassis settings"),
    "settings.dscc.refund": ("ফেরত সেটিংস", "Refund settings"),
    "settings.police.fitness": ("পুলিশ ফিটনেস সেটিংস", "Police fitness settings"),
    "settings.police.countersign": ("পুলিশ প্রতিস্বাক্ষর সেটিংস", "Police countersign settings"),
    "settings.police.assignment": ("পুলিশ কাজ বণ্টন সেটিংস", "Police task and booking settings"),
    "settings.police.enforcement": ("পুলিশ আইন প্রয়োগ সেটিংস", "Police enforcement settings"),
    "settings.system": ("সিস্টেম সেটিংস", "System settings"),
}
PERMISSIONS = (
    *PERMISSIONS,
    *(
        _p(
            code,
            module_of_permission(code),
            ACTION,
            *_SETTINGS_NAMES[code],
            f"Change the {code} settings",
        )
        for code in sorted(SETTINGS_PERMISSIONS)
    ),
)
PERMISSION_CODES: frozenset[str] = frozenset(p.code for p in PERMISSIONS)
# the Police and System settings are not the DSCC administrator's (REVISION_W §7)
POLICE_SETTINGS: frozenset[str] = frozenset(
    c for c in SETTINGS_PERMISSIONS if c.startswith("settings.police.")
)
DSCC_EXCLUDED: frozenset[str] = POLICE_SETTINGS | {
    "settings.system",
    "citizen_account.set_password",  # X9.3: a temporary password is the super administrator's
    "card.reprint_defect",  # X17: a defective card is re-printed by the super administrator
}
_BY_CODE = {p.code: p for p in PERMISSIONS}


def codes_of_kind(*kinds: str) -> set[str]:
    return {p.code for p in PERMISSIONS if p.kind in kinds}


@dataclass(frozen=True)
class RoleDef:
    code: str
    name_bn: str
    name_en: str
    rank: int
    description_bn: str
    description_en: str
    permissions: frozenset[str]
    kind: str = "DSCC"  # which organisation kind may hold the role (W1.1)
    is_org_admin: bool = False  # manages the users of its organisation


# W1.1 / ADR-W-001: the organisation kind of every default role (anything not listed is DSCC)
ROLE_KINDS: dict[str, str] = {
    "super_admin": "SYSTEM",
    "police_admin": "POLICE",
    "police_inspector": "POLICE",
    "police_countersigner": "POLICE",
    "police_operator": "POLICE",
    "case_officer": "POLICE",
    "police_viewer": "POLICE",
    "manufacturer_admin": "MANUFACTURER",
    "manufacturer_user": "MANUFACTURER",
    "committee_member": "COMMITTEE",  # X3.4
    "committee_chair": "COMMITTEE",
}
ORG_ADMIN_ROLES = frozenset({"dscc_admin", "police_admin", "manufacturer_admin"})

_ALL_PAGES = codes_of_kind(PAGE)
_ASSISTANT = {"assistant.use"}
_BASE = {"page.dashboard", "file.upload", "staff.edit_own_profile", "document.view"}

_ADMIN = (
    _ALL_PAGES
    | {
        "user.manage",
        "user.reset_password",
        "role.manage",
        "settings.rules_manage",
        "settings.fees_manage",
        "finance.tax_manage",
        "settings.number_format_manage",
        "settings.plate_manage",
        "settings.card_manage",
        "finance.mushak_view",
        "settings.geo_manage",
        "geo.area_manage",
        "geo.area_add_unlisted",
        "staff.edit_own_profile",
        "document.view",
        "staff.manage_profiles",
        "settings.signatory_manage",
        "settings.policies_manage",
        "settings.fleet_masters_manage",
        "chassis.view",
        "chassis.manage",
        "chassis.import",
        "chassis.unfreeze",
        "audit.view",
        "data.import",
        "intercc.manage",
        "gps.manage_devices",
        "notification.templates_manage",
        "notification.log_view",
        "notification.sms_log_view",  # X8.2: the SMS log
        "person.nid_verify",
        "report.operations",
    }
    | _ASSISTANT
    | {"file.upload"}
)


def _role(
    code: str,
    bn: str,
    en: str,
    rank: int,
    desc_bn: str,
    desc_en: str,
    permissions: set[str],
) -> RoleDef:
    unknown = permissions - PERMISSION_CODES
    if unknown:  # a typo in a default role must fail at import, not silently grant nothing
        raise ValueError(f"Role {code}: unknown permission codes {sorted(unknown)}")
    if permissions & {"page.owners", "page.vehicles", "page.licences"} and code != "auditor":
        # R2.2: whoever opens owner, vehicle or licence profiles may also scan a QR to them (a
        # test pins the list of roles that hold it)
        permissions = permissions | {"profile.view_via_qr"}
    if "appointment.schedule" in permissions and code != "garage_inspector":
        # B-045: whoever set driving exams keeps the page, the garage inspector does not
        permissions = permissions | {"page.driving_exam"}
    return RoleDef(
        code,
        bn,
        en,
        rank,
        desc_bn,
        desc_en,
        frozenset(permissions),
        ROLE_KINDS.get(code, "DSCC"),
        code in ORG_ADMIN_ROLES,
    )


# X10.1 (ADR-X82): the Reviewer (`verification_officer`) was merged into `officer`. Its rights
# live on in `officer`; the role row is deactivated by the data migration `iam/0023` (history stays
# readable) and is no longer a default role.
RETIRED_ROLES: frozenset[str] = frozenset({"verification_officer"})
_REVIEWER = {
    "chassis.view",
    "page.chassis_review",
    "chassis.verify",
    "chassis.unfreeze",
    "person.nid_verify",
    "page.map",
    "page.applications",
    "application.view",
    "application.verify_documents",
    "application.change_garage",
    "geo.area_add_unlisted",
    "application.return",
    "application.request_clarification",
    "person.verify_nid",
    "page.approvals",
    "approval.act",
    "page.owners",
    "page.drivers",
    # X3.3: sets exams and visits and fills their checklists
    "page.appointments",
    "appointment.schedule",
    "page.checklists",
    "checklist.fill",
}


DEFAULT_ROLES: tuple[RoleDef, ...] = (
    _role(
        "super_admin",
        "সুপার অ্যাডমিন",
        "Super administrator",
        90,
        "সুপার অ্যাডমিন: সব অনুমতি (ভেন্ডর/আইটি)",
        "Super admin: every permission (vendor / IT)",
        set(PERMISSION_CODES),
    ),
    _role(
        "dscc_admin",
        "ডিএসসিসি অ্যাডমিন",
        "DSCC administrator",
        80,
        "অ্যাডমিন: ব্যবহারকারী, রোল, সেটিংস ও অডিট; সব পাতা দেখেন",
        "Admin: users, roles, settings and audit; sees every page",
        # every permission except the Police and System settings (and seed_roles keeps it so)
        set(PERMISSION_CODES) - DSCC_EXCLUDED,
    ),
    _role(
        "cro",
        "সিআরও",
        "CRO",
        50,
        "অনুমোদনকারী: চূড়ান্ত অনুমোদন বা প্রত্যাখ্যান, এসকেলেশন, স্থগিত, আপিল",
        "Approver: final approval or rejection, escalation, suspension, appeals",
        _BASE
        | _ASSISTANT
        | {
            "chassis.view",
            "page.chassis_review",
            "chassis.approve",
            "chassis.unfreeze",
            "tags.view",  # the Tags page opens on it (audit X13: the CRO could not reach it)
            "tags.allocate",
            "tags.plate_desk",
            "tags.verify",
            "finance.mushak_view",
            "finance.mushak_cancel",
            "person.nid_verify",
            "page.zone_dashboard",
            "page.map",
            "page.applications",
            "application.view",
            "page.approvals",
            "approval.act",
            "approval.escalate",
            "approval.view_all",
            "page.vehicles",
            "geo.area_add_unlisted",
            "registration.approve_final",
            "registration.reject",
            "registration.suspend",
            "registration.suspend_for_case",
            "page.licences",
            "licence.suspend",
            "licence.reinstate",
            "licence.cancel",
            "page.appointments",
            "page.checklists",
            "page.enforcement",
            "case.view",
            "appeal.decide",
            "page.reports",
            "report.operations",
            "report.export",
            "gps.view_live",
        },
    ),
    _role(
        "police_countersigner",
        "পুলিশ প্রতিস্বাক্ষরকারী",
        "Police countersigner",
        40,
        "ট্রাফিক প্রতিস্বাক্ষরকারী: ফিটনেস সনদে প্রতিস্বাক্ষর",
        "Traffic countersigner: countersigns fitness certificates",
        _BASE
        | _ASSISTANT
        | {
            "page.fitness",
            "page.police_bookings",
            "page.police_dashboard",
            "fitness.countersign",
            "page.approvals",
            "approval.act",
            "page.vehicles",
            "page.reports",
            "report.operations",
            "report.export",
        },
    ),
    _role(
        "police_inspector",
        "পুলিশ পরিদর্শক",
        "Police inspector",
        30,
        "পরিদর্শক: পরিদর্শন, মাঠ স্ক্যান ও লঙ্ঘন",
        "Inspector: inspections, field scans and violations",
        _BASE
        | _ASSISTANT
        | {
            "page.map",
            "page.fitness",
            "page.police_bookings",
            "page.police_dashboard",
            "booking.manage",
            "slot.manage",
            "inspection.record",
            "tags.verify",
            "page.watch",
            "watch.manage",
            "scan.perform",
            "violation.record",
            "page.enforcement",
            "case.view",  # sees the cases they file (ADR-X88)
            "page.approvals",
            "approval.act",
            "page.vehicles",
            "page.reports",
            "report.operations",
            "report.export",
        },
    ),
    _role(
        "case_officer",
        "মামলা কর্মকর্তা",
        "Case officer",
        30,
        "এনফোর্সমেন্ট কর্মকর্তা: মামলা ও ব্যবস্থা গ্রহণ",
        "Enforcement officer: cases and actions",
        _BASE
        | _ASSISTANT
        | {
            "page.zone_dashboard",
            "page.map",
            "page.enforcement",
            "page.vehicles",
            "page.watch",
            "watch.manage",
            "case.manage",
            "violation.record",
            "scan.perform",
            "accident.record",
            "accident.manage",
            "gps.view_live",
            "gps.view_tracks",
            "page.reports",
            "report.operations",
            "report.export",
            # no settings.police.enforcement: only administrators change master settings (X1.3)
        },
    ),
    _role(
        "finance_officer",
        "অর্থ কর্মকর্তা",
        "Finance officer",
        30,
        "কর কর্মকর্তা: ইনভয়েস, বাতিল, মওকুফ, রাজস্ব প্রতিবেদন ও ফেরত",
        "Tax officer: invoices, cancellations, waivers, revenue reports and refunds",
        _BASE
        | _ASSISTANT
        | {
            "page.zone_dashboard",
            "page.revenue",
            "finance.mushak_view",
            "finance.mushak_cancel",
            "invoice.create",
            "invoice.cancel",
            "payment.record_counter",
            "payment.record_dscc",
            "payment.reverse",
            "reconciliation.manage",
            "finance.refund_decide",
            "cycle.waive",
            "page.reports",
            "report.operations",
            "report.revenue",
            "report.export",
            "report.schedule",
        },
    ),
    _role(
        "officer",
        "কর্মকর্তা",
        "Officer",
        30,  # X10.1: the merged Reviewer + Officer keeps the reviewer's rank (escalation)
        "নথি যাচাই, ফেরত ও ব্যাখ্যা চাওয়া, এনআইডি যাচাই; প্রোফাইল, গ্যারেজ, আবেদন ও নথি ইস্যু",
        "Verifies documents, returns or asks for clarification, checks NIDs; profiles, garages, "
        "applications and issuing documents",
        _BASE
        | _ASSISTANT
        | _REVIEWER
        | {
            "chassis.view",
            "person.nid_verify",
            "page.zone_dashboard",
            "page.map",
            "page.applications",
            "application.view",
            "application.edit_draft",
            "page.approvals",
            "approval.act",
            "page.vehicles",
            "vehicle.manage",
            "registration.issue_documents",
            "registration.print_plate",
            "registration.print_card",
            "registration.transfer",  # may start a transfer or cancellation (P3.5); the
            "registration.cancel",  # approval chain still decides
            "application.create_counter",  # services after registration (W8 audit, D2)
            "page.revenue",  # X2.3: the officer takes the payment of a counter application
            "payment.record_counter",
            "payment.record_dscc",
            "page.owners",
            "page.drivers",
            "person.create",
            "person.edit",
            "driver.issue_card",
            "driver.apply_licence",
            "page.garages",
            "garage.manage",
            "accident.record",
            "page.enforcement",
            "case.view",  # read-only cases of their zone (X1.3)
            "page.reports",
            "report.operations",
            "report.export",
        },
    ),
    _role(
        "data_entry_operator",
        "ডেটা এন্ট্রি অপারেটর",
        "Data entry operator",
        10,
        "অপারেটর: কাউন্টারে আবেদন, ব্যক্তি তৈরি ও কাউন্টার পরিশোধ গ্রহণ",
        "Operator: counter applications, creating persons, counter payments",
        _BASE
        | {
            "page.vehicles",  # opens the vehicle page, where the services start (W8 audit, D2)
            "page.citizen_accounts",  # X9.3: finds the citizen's account and sends a reset link
            "citizen_account.reset_password",
            "chassis.view",
            "person.nid_verify",
            "page.applications",
            "application.create_counter",
            "application.edit_draft",
            "application.view",
            "page.owners",
            "page.drivers",
            "person.create",
            "vehicle.manage",
            "page.revenue",
            "payment.record_counter",
            "payment.record_dscc",
            "driver.apply_licence",
        },
    ),
    _role(
        "police_viewer",
        "পুলিশ (দর্শক)",
        "Police viewer",
        5,
        "রাস্তায় যানবাহন ও মালিকের প্রোফাইল দেখা (শুধু পড়া, সব অঞ্চল)",
        "Roadside view of vehicle and owner profiles (read only, all zones)",
        _BASE
        | {
            "chassis.view",
            "page.owners",
            "page.vehicles",
            "page.watch",
            "profile.view_via_qr",
        },
    ),
    _role(
        "auditor",
        "নিরীক্ষক",
        "Auditor",
        0,
        "নিরীক্ষক: সব জায়গায় শুধু পড়া, অডিট লগ",
        "Auditor: read-only everywhere, audit log",
        set(_ALL_PAGES)
        | codes_of_kind(REPORT)
        | _ASSISTANT
        | {"audit.view", "gps.view_live", "document.view", "chassis.view", "finance.mushak_view"},
    ),
    _role(
        "collection_desk",
        "কালেকশন ডেস্ক",
        "Collection desk",
        15,
        "নিবন্ধিত নথি মালিকের কাছে হস্তান্তর",
        "Hands the plate, card and Blue Book to the owner",
        _BASE
        | {
            "page.approvals",
            "approval.act",
            "chassis.view",
            "page.applications",
            "application.view",
            "page.vehicles",
            "page.owners",
            "registration.issue_documents",
            "registration.print_plate",
            "registration.print_card",
            "registration.handover",
            "tags.view",  # the Tags page (Plates tab) opens on it (audit X13)
            "tags.plate_desk",
            "tags.verify",
            "payment.record_counter",
            "payment.record_dscc",
            "page.revenue",
        },
    ),
    _role(
        "report_viewer",
        "প্রতিবেদন দর্শক",
        "Report viewer",
        5,
        "ড্যাশবোর্ড ও প্রতিবেদন দেখা",
        "Dashboards and reports, read only",
        _BASE | {"page.zone_dashboard", "page.map", "page.reports", "report.operations"},
    ),
    _role(
        "police_operator",
        "পুলিশ অপারেটর",
        "Police operator",
        10,
        "পুলিশের তথ্য এন্ট্রি ও কাউন্টার",
        "Police data entry and counter",
        _BASE
        | {
            "page.revenue",
            "payment.record_counter",
            "payment.record_police",
            "chassis.view",
            "page.owners",
            "page.vehicles",
            "page.fitness",
            "page.police_bookings",
            "page.police_dashboard",
            "booking.manage",
            "slot.manage",
            "profile.view_via_qr",
        },
    ),
)

_POLICE_OPERATIONAL = frozenset().union(
    *(r.permissions for r in DEFAULT_ROLES if r.kind == "POLICE")
)
_MANUFACTURER = frozenset(
    {"page.manufacturer", "manufacturer.chassis_manage", "manufacturer.sales", "tags.install"}
)
_ORG_USER_ADMIN = frozenset(
    {
        "page.users",
        "user.manage",
        "user.reset_password",
        "page.roles",
        "role.manage",
        "org.user_manage",
    }
)

DEFAULT_ROLES = (
    *DEFAULT_ROLES,
    _role(
        "police_admin",
        "পুলিশ অ্যাডমিন",
        "Police administrator",
        70,
        "পুলিশের ব্যবহারকারী ও রোল ব্যবস্থাপনা",
        "Manages the police users and roles",
        set(
            _POLICE_OPERATIONAL
            | _ORG_USER_ADMIN
            | POLICE_SETTINGS
            | {"division.manage", "tags.view", "tags.manage_readers"}
        ),
    ),
    _role(
        "manufacturer_admin",
        "প্রস্তুতকারক অ্যাডমিন",
        "Manufacturer administrator",
        60,
        "প্রস্তুতকারক প্রতিষ্ঠানের ব্যবহারকারী ব্যবস্থাপনা",
        "Manages the users of one manufacturer",
        (_BASE - {"document.view"}) | _MANUFACTURER | {"manufacturer.apply"} | set(_ORG_USER_ADMIN),
    ),
    _role(
        "manufacturer_user",
        "প্রস্তুতকারক ব্যবহারকারী",
        "Manufacturer user",
        10,
        "চেসিস তালিকা তৈরি",
        "Prepares the chassis lists",
        # no `document.view`: that reads the people's and applications' documents of DSCC
        (_BASE - {"document.view"}) | _MANUFACTURER,
    ),
)

# X3.5: the licensing roles of DSCC (REVISION_X §10). Their module grants are the licensing
# engine and the application pages; the module features (X4 to X7) add their own rights
_LICENCE_STAFF = _BASE | {"page.applications", "application.view", "page.licences"}
_DECIDER = {"page.approvals", "approval.act"}
DEFAULT_ROLES = (
    *DEFAULT_ROLES,
    _role(
        "licence_verification_officer",
        "লাইসেন্স যাচাই কর্মকর্তা",
        "Licence verification officer",
        30,
        "লাইসেন্স আবেদনের তথ্য ও নথি যাচাই",
        "Verifies licence applications and their documents",
        _LICENCE_STAFF
        | _DECIDER
        | {
            "page.speedometers",
            "application.verify_documents",
            "application.return",
            "application.request_clarification",
            # the verification is a NID check against the mock portal (X6.1 §3): without it the
            # officer had no way to run the check (X6.1 audit)
            "person.nid_verify",
        },
    ),
    _role(
        "dl_examiner",
        "ড্রাইভিং পরীক্ষক",
        "Driving examiner",
        30,
        "ড্রাইভিং পরীক্ষার সময় নির্ধারণ ও নম্বর প্রদান",
        "Sets driving exams and fills the score sheets",
        _LICENCE_STAFF
        # ADR-X84: the role owns a stage of its chain, so it must be able to finish it
        | _DECIDER
        | {"page.appointments", "appointment.schedule", "page.checklists", "checklist.fill"},
    ),
    _role(
        "dl_issuing_officer",
        "ড্রাইভিং লাইসেন্স ইস্যুকারী কর্মকর্তা",
        "Driving licence issuing officer",
        30,
        "ড্রাইভিং লাইসেন্স অনুমোদন",
        "Approves or disapproves driving licences",
        # reads the signed score sheet of the exam it decides on (walk 2026-12-26)
        _LICENCE_STAFF | _DECIDER | {"page.checklists"},
    ),
    _role(
        "garage_inspector",
        "গ্যারেজ পরিদর্শক",
        "Garage inspector",
        30,
        "গ্যারেজ ও চার্জিং পয়েন্ট পরিদর্শন",
        "Visits garages and charging points and fills the site checklists",
        _LICENCE_STAFF
        # ADR-X84: the role owns a stage of its chain, so it must be able to finish it
        | _DECIDER
        | {
            "page.garages",
            "page.appointments",
            "appointment.schedule",
            "page.checklists",
            "checklist.fill",
        },
    ),
    _role(
        "licence_issuer",
        "লাইসেন্স ইস্যুকারী",
        "Licence issuer",
        30,
        "অনুমোদিত লাইসেন্স ইস্যু",
        "Issues approved licences",
        _LICENCE_STAFF | _DECIDER | {"manufacturer.issue_licence"},
    ),
)

# X3.4: a seat on a licence committee. Nothing of the city: only the committee's own rounds, the
# checklists of the visits one is put on, and uploading a file. Held by Committee users, and by
# DSCC or Police users who sit on a committee (ADR-X34).
_COMMITTEE_SEAT = {
    "page.committee",
    "committee.vote",
    "committee.secretary",  # used only by the member the committee names member-secretary
    "page.appointments",
    "page.checklists",
    "checklist.fill",
    "file.upload",
    "staff.edit_own_profile",
}
DEFAULT_ROLES = (
    *DEFAULT_ROLES,
    _role(
        "committee_member",
        "কমিটি সদস্য",
        "Committee member",
        0,  # a seat is not seniority: it must not move a person's escalation rank
        "লাইসেন্স কমিটির সদস্য",
        "A member of a licence committee",
        set(_COMMITTEE_SEAT),
    ),
    _role(
        "committee_chair",
        "কমিটি সভাপতি",
        "Committee chair",
        0,
        "লাইসেন্স কমিটির সভাপতি",
        "The chair of a licence committee",
        _COMMITTEE_SEAT | {"committee.decide"},
    ),
)

ROLE_CODES: frozenset[str] = frozenset(r.code for r in DEFAULT_ROLES)
