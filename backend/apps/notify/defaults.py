# ruff: noqa: E501
"""Default notification rules and templates (seeded by ``seed_templates``; an admin edits them in
Settings → Notifications). A new event (for example a P4 payment) is added here and in
``catalogue.py``: no other code changes. Variables must be offered by the event (validated).

**The text message of an event is not here** (X8.2): the short English text of every event that
also sends an e-mail lives in ``sms_texts.py``, in one place, so the length limit can be checked
for all of them at once. This file holds the rules (who gets what, on which channel) and the
e-mail and in-app texts.
"""

from typing import NamedTuple


class Text(NamedTuple):
    subject_bn: str
    subject_en: str
    body_bn: str
    body_en: str


# the DSCC officers of the zone hear of every change of a registration's standing (W8.2)
DSCC_OFFICERS: list[tuple[str, list[str]]] = [
    ("ZONE_ROLE:cro", ["IN_APP"]),
    ("ZONE_ROLE:officer", ["IN_APP"]),
]

# (event code) -> ([(audience, [channels])], {channel: Text})
DEFAULTS: dict[str, tuple[list[tuple[str, list[str]]], dict[str, Text]]] = {
    "application.submitted": (
        [("APPLICANT", ["EMAIL", "IN_APP"]), ("ZONE_ROLE:officer", ["IN_APP"])],
        {
            "EMAIL": Text(
                "আবেদন {{ application_no }} জমা হয়েছে",
                "Application {{ application_no }} received",
                "প্রিয় {{ recipient_name }},\n\nআপনার {{ application_type }} আবেদনটি ({{ application_no }}) জমা হয়েছে। অনুমোদনের অগ্রগতি আপনি পোর্টালে দেখতে পারবেন।",
                "Dear {{ recipient_name }},\n\nYour {{ application_type }} application ({{ application_no }}) has been received. You can follow its progress in the portal.",
            ),
            "IN_APP": Text(
                "নতুন আবেদন {{ application_no }}",
                "Application {{ application_no }} submitted",
                "{{ application_type }} · {{ zone_name }}",
                "{{ application_type }} · {{ zone_name }}",
            ),
        },
    ),
    "form.bought": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "ফরম কেনা হয়েছে: আবেদন নম্বর {{ application_no }}",
                "Form bought: application number {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ফরমের ফি গৃহীত হয়েছে। আপনার আবেদন নম্বর {{ application_no }}। এখন ফরম-১ পূরণ করে জমা দিন।",
                "Dear {{ recipient_name }},\n\nYour form fee has been received. Your application number is {{ application_no }}. Now fill in Form-1 and submit it.",
            ),
            "IN_APP": Text(
                "আবেদন নম্বর {{ application_no }}",
                "Application number {{ application_no }}",
                "ফরম-১ পূরণ করে জমা দিন।",
                "Fill in Form-1 and submit it.",
            ),
        },
    ),
    "booking.requested": (
        [("DIVISION_STAFF", ["IN_APP"])],
        {
            "IN_APP": Text(
                "পরিদর্শনের নতুন বুকিং: {{ application_no }}",
                "New inspection booking: {{ application_no }}",
                "বিভাগ: {{ division_name }}। নিশ্চিত করুন বা অন্য সময় দিন।",
                "Division: {{ division_name }}. Confirm it or offer another time.",
            ),
        },
    ),
    "booking.confirmed": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পরিদর্শনের সময় নিশ্চিত: {{ application_no }}",
                "Inspection time confirmed: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার রিকশার পরিদর্শন {{ scheduled_on }} তারিখে {{ start_time }} টায়, {{ place_name }}-এ নির্ধারিত হয়েছে। প্রয়োজনীয় কাগজ ও গাড়ি নিয়ে সময়মতো আসুন।",
                "Dear {{ recipient_name }},\n\nYour rickshaw inspection is fixed for {{ scheduled_on }} at {{ start_time }}, {{ place_name }}. Please bring the vehicle and your papers on time.",
            ),
            "IN_APP": Text(
                "পরিদর্শন: {{ scheduled_on }}, {{ start_time }}",
                "Inspection: {{ scheduled_on }}, {{ start_time }}",
                "{{ place_name }}",
                "{{ place_name }}",
            ),
        },
    ),
    "booking.rescheduled": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পরিদর্শনের সময় বদলেছে: {{ application_no }}",
                "Inspection time changed: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nপুলিশ আপনার পরিদর্শনের সময় বদলেছে। নতুন সময়: {{ scheduled_on }}, {{ start_time }}, {{ place_name }}।",
                "Dear {{ recipient_name }},\n\nThe police changed your inspection time. New time: {{ scheduled_on }}, {{ start_time }}, {{ place_name }}.",
            ),
            "IN_APP": Text(
                "পরিদর্শনের নতুন সময়: {{ scheduled_on }}, {{ start_time }}",
                "New inspection time: {{ scheduled_on }}, {{ start_time }}",
                "{{ place_name }}",
                "{{ place_name }}",
            ),
        },
    ),
    "booking.cancelled": (
        [("APPLICANT", ["IN_APP"]), ("DIVISION_STAFF", ["IN_APP"])],
        {
            "IN_APP": Text(
                "পরিদর্শনের বুকিং বাতিল: {{ application_no }}",
                "Inspection booking cancelled: {{ application_no }}",
                "নতুন সময় নিতে আবেদনের পাতায় যান।",
                "Book a new time from the application page.",
            ),
        },
    ),
    "booking.no_show": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পরিদর্শনে অনুপস্থিত: {{ application_no }}",
                "Missed inspection: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nনির্ধারিত সময়ে ({{ scheduled_on }}, {{ start_time }}) রিকশা হাজির হয়নি। আবেদনের পাতা থেকে নতুন সময় নিন।",
                "Dear {{ recipient_name }},\n\nThe vehicle did not come at the fixed time ({{ scheduled_on }}, {{ start_time }}). Please book a new time from the application page.",
            ),
            "IN_APP": Text(
                "পরিদর্শনে অনুপস্থিত",
                "Missed inspection",
                "নতুন সময় নিন।",
                "Book a new time.",
            ),
        },
    ),
    "booking.reminder_day": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আগামীকাল পরিদর্শন: {{ application_no }}",
                "Inspection tomorrow: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার রিকশার পরিদর্শন {{ scheduled_on }} তারিখে {{ start_time }} টায়, {{ place_name }}-এ।",
                "Dear {{ recipient_name }},\n\nYour rickshaw inspection is on {{ scheduled_on }} at {{ start_time }}, {{ place_name }}.",
            ),
            "IN_APP": Text(
                "পরিদর্শনের অনুস্মারক",
                "Inspection reminder",
                "{{ scheduled_on }}, {{ start_time }}, {{ place_name }}",
                "{{ scheduled_on }}, {{ start_time }}, {{ place_name }}",
            ),
        },
    ),
    "booking.reminder_soon": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "কিছুক্ষণ পরে পরিদর্শন: {{ application_no }}",
                "Inspection soon: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআজ {{ start_time }} টায় {{ place_name }}-এ আপনার রিকশার পরিদর্শন।",
                "Dear {{ recipient_name }},\n\nYour rickshaw inspection is today at {{ start_time }}, {{ place_name }}.",
            ),
            "IN_APP": Text(
                "আজ পরিদর্শন, {{ start_time }}",
                "Inspection today, {{ start_time }}",
                "{{ place_name }}",
                "{{ place_name }}",
            ),
        },
    ),
    "form.expired": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "ফরমের মেয়াদ শেষ: আবেদন নম্বর {{ application_no }}",
                "Form expired: application number {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ফরম ({{ application_no }}) নির্ধারিত সময়ের মধ্যে জমা না দেওয়ায় বাতিল হয়েছে। প্রয়োজনে নতুন ফরম কিনুন।",
                "Dear {{ recipient_name }},\n\nYour form ({{ application_no }}) was cancelled because Form-1 was not submitted in time. Buy a new form if you still need one.",
            ),
            "IN_APP": Text(
                "ফরমের মেয়াদ শেষ {{ application_no }}",
                "Form expired {{ application_no }}",
                "নতুন ফরম কিনতে পারেন।",
                "You can buy a new form.",
            ),
        },
    ),
    "application.returned": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আবেদন {{ application_no }} সংশোধনের জন্য ফেরত",
                "Application {{ application_no }} needs corrections",
                "প্রিয় {{ recipient_name }},\n\nআপনার আবেদনটি ({{ application_no }}) সংশোধনের জন্য ফেরত পাঠানো হয়েছে। কারণ দেখে নথি যোগ করে আবার জমা দিন।",
                "Dear {{ recipient_name }},\n\nYour application ({{ application_no }}) was returned for corrections. Please read the reason, add what is missing and submit it again.",
            ),
            "IN_APP": Text(
                "আবেদন {{ application_no }} ফেরত এসেছে",
                "Application {{ application_no }} returned",
                "সংশোধন করে আবার জমা দিন।",
                "Please correct it and submit again.",
            ),
        },
    ),
    "application.clarification_requested": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আবেদন {{ application_no }}: একটি প্রশ্ন আছে",
                "Application {{ application_no }}: a question for you",
                "প্রিয় {{ recipient_name }},\n\nআপনার আবেদনের ({{ application_no }}) বিষয়ে কর্মকর্তা একটি প্রশ্ন করেছেন। উত্তর না দেওয়া পর্যন্ত সময়সীমা স্থগিত থাকবে।",
                "Dear {{ recipient_name }},\n\nAn officer has asked a question about your application ({{ application_no }}). The deadline is paused until you answer.",
            ),
            "IN_APP": Text(
                "আবেদন {{ application_no }}: প্রশ্নের উত্তর দিন",
                "Application {{ application_no }}: please answer",
                "কর্মকর্তা একটি প্রশ্ন করেছেন।",
                "An officer asked a question.",
            ),
        },
    ),
    "application.approved": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আবেদন {{ application_no }} অনুমোদিত হয়েছে",
                "Application {{ application_no }} approved",
                "প্রিয় {{ recipient_name }},\n\nসুখবর! আপনার {{ application_type }} আবেদনটি ({{ application_no }}) অনুমোদিত হয়েছে।",
                "Dear {{ recipient_name }},\n\nGood news: your {{ application_type }} application ({{ application_no }}) has been approved.",
            ),
            "IN_APP": Text(
                "আবেদন {{ application_no }} অনুমোদিত",
                "Application {{ application_no }} approved",
                "{{ application_type }}",
                "{{ application_type }}",
            ),
        },
    ),
    "application.rejected": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আবেদন {{ application_no }} প্রত্যাখ্যাত",
                "Application {{ application_no }} rejected",
                "প্রিয় {{ recipient_name }},\n\nদুঃখিত, আপনার আবেদনটি ({{ application_no }}) প্রত্যাখ্যান করা হয়েছে। প্রত্যাখ্যানের নোটিশ পোর্টালে আছে। আপনি {{ appeal_deadline }} তারিখের মধ্যে আপিল করতে পারবেন।",
                "Dear {{ recipient_name }},\n\nWe are sorry: your application ({{ application_no }}) was rejected. The rejection notice is in the portal. You may appeal until {{ appeal_deadline }}.",
            ),
            "IN_APP": Text(
                "আবেদন {{ application_no }} প্রত্যাখ্যাত",
                "Application {{ application_no }} rejected",
                "আপিলের শেষ দিন {{ appeal_deadline }}।",
                "Last day to appeal: {{ appeal_deadline }}.",
            ),
        },
    ),
    "registration.issued": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নিবন্ধন সম্পন্ন: {{ plate_no }}",
                "Registration issued: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ই-রিকশার নিবন্ধন সম্পন্ন হয়েছে।\nনিবন্ধন নম্বর: {{ registration_no }}\nনম্বর প্লেট: {{ plate_no }}\nমেয়াদ: {{ valid_until }}\n\nব্লু-বুক ও প্লেট পোর্টাল থেকে ডাউনলোড করতে পারবেন।",
                "Dear {{ recipient_name }},\n\nYour e-rickshaw is registered.\nRegistration no.: {{ registration_no }}\nPlate: {{ plate_no }}\nValid until: {{ valid_until }}\n\nYou can download the Blue Book and the plate from the portal.",
            ),
            "IN_APP": Text(
                "নিবন্ধন সম্পন্ন: {{ plate_no }}",
                "Registration issued: {{ plate_no }}",
                "{{ registration_no }} · {{ valid_until }} পর্যন্ত",
                "{{ registration_no }} · valid until {{ valid_until }}",
            ),
        },
    ),
    "application.appealed": (
        [("PERMISSION:appeal.decide", ["IN_APP"])],
        {
            "IN_APP": Text(
                "নতুন আপিল: {{ application_no }}",
                "New appeal: {{ application_no }}",
                "{{ application_type }} · {{ zone_name }}",
                "{{ application_type }} · {{ zone_name }}",
            ),
        },
    ),
    "appeal.decided": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আপিল {{ appeal_no }}: {{ decision }}",
                "Appeal {{ appeal_no }}: {{ decision }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার আপিলের ({{ appeal_no }}) সিদ্ধান্ত হয়েছে: {{ decision }}। বিস্তারিত সিদ্ধান্তপত্র পোর্টালে আছে।",
                "Dear {{ recipient_name }},\n\nYour appeal ({{ appeal_no }}) has been decided: {{ decision }}. The decision letter is in the portal.",
            ),
            "IN_APP": Text(
                "আপিলের সিদ্ধান্ত: {{ decision }}",
                "Appeal decided: {{ decision }}",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
        },
    ),
    "task.assigned": (
        [("TASK_ASSIGNEES", ["IN_APP"])],
        {
            "IN_APP": Text(
                "নতুন কাজ: {{ application_no }}",
                "New task: {{ application_no }}",
                "{{ step_name }} · সময়সীমা {{ due_on }}",
                "{{ step_name }} · due {{ due_on }}",
            ),
        },
    ),
    "task.escalated": (
        [("ESCALATION_TARGET", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আপনার কাছে পাঠানো হয়েছে: {{ application_no }}",
                "Escalated to you: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ application_no }} আবেদনের কাজটি ({{ step_name }}) আপনার কাছে পাঠানো হয়েছে।\nকারণ: {{ reason }}",
                "Dear {{ recipient_name }},\n\nThe task ({{ step_name }}) of application {{ application_no }} was escalated to you.\nReason: {{ reason }}",
            ),
            "IN_APP": Text(
                "আপনার কাছে পাঠানো: {{ application_no }}",
                "Escalated to you: {{ application_no }}",
                "{{ step_name }} · {{ reason }}",
                "{{ step_name }} · {{ reason }}",
            ),
        },
    ),
    "task.sla_amber": (
        [("TASK_ASSIGNEES", ["IN_APP"])],
        {
            "IN_APP": Text(
                "সময় ঘনিয়ে আসছে: {{ application_no }}",
                "Deadline approaching: {{ application_no }}",
                "{{ step_name }} · সময়সীমা {{ due_on }}",
                "{{ step_name }} · due {{ due_on }}",
            ),
        },
    ),
    "task.sla_breached": (
        [("TASK_ASSIGNEES", ["EMAIL", "IN_APP"]), ("ZONE_ROLE:cro", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "সময় পেরিয়েছে: {{ application_no }}",
                "Deadline missed: {{ application_no }}",
                "{{ application_no }} আবেদনের কাজটির ({{ step_name }}) সময়সীমা {{ due_on }} পেরিয়ে গেছে।",
                "The task ({{ step_name }}) of application {{ application_no }} missed its deadline of {{ due_on }}.",
            ),
            "IN_APP": Text(
                "সময় পেরিয়েছে: {{ application_no }}",
                "Deadline missed: {{ application_no }}",
                "{{ step_name }} · {{ due_on }}",
                "{{ step_name }} · {{ due_on }}",
            ),
        },
    ),
    "application.reg_fee_reversed": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নিবন্ধন ফি পরিশোধ বাতিল: {{ application_no }}",
                "Registration fee payment reversed: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ application_no }} আবেদনের নিবন্ধন ফির পরিশোধ বাতিল হয়েছে। আবেদন চালিয়ে যেতে ফি আবার পরিশোধ করুন।",
                "Dear {{ recipient_name }},\n\nThe registration fee payment of application {{ application_no }} was reversed. Please pay the fee again to continue.",
            ),
            "IN_APP": Text(
                "নিবন্ধন ফি আবার দিন",
                "Pay the registration fee again",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
        },
    ),
    "registration.service_done": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "সেবা সম্পন্ন: {{ application_no }}",
                "Service completed: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ application_no }} আবেদনের সেবা সম্পন্ন হয়েছে।",
                "Dear {{ recipient_name }},\n\nThe service you asked for in application {{ application_no }} is complete.",
            ),
            "IN_APP": Text(
                "সেবা সম্পন্ন",
                "Service completed",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
        },
    ),
    "registration.handed_over": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নথি গ্রহণ সম্পন্ন: {{ application_no }}",
                "Documents received: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ application_no }} আবেদনের নিবন্ধনের নথি আপনাকে হস্তান্তর করা হয়েছে। আপনার ই-রিকশা এখন নিবন্ধিত।",
                "Dear {{ recipient_name }},\n\nThe documents of registration {{ application_no }} were handed over to you. Your e-rickshaw is now registered.",
            ),
            "IN_APP": Text(
                "নথি গ্রহণ সম্পন্ন",
                "Documents received",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
        },
    ),
    "application.reg_fee_due_soon": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নিবন্ধন ফি {{ due_on }} তারিখের মধ্যে দিন: {{ application_no }}",
                "Pay the registration fee by {{ due_on }}: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ application_no }} আবেদনের নিবন্ধন ফি {{ amount }} {{ due_on }} তারিখের মধ্যে পরিশোধ করুন। না করলে আবেদনটি বাতিল হতে পারে।",
                "Dear {{ recipient_name }},\n\nPlease pay the registration fee of {{ amount }} for application {{ application_no }} by {{ due_on }}. Otherwise the application may be cancelled.",
            ),
            "IN_APP": Text(
                "নিবন্ধন ফি দিন: আর {{ days_left }} দিন",
                "Pay the registration fee: {{ days_left }} days left",
                "{{ application_no }} · {{ amount }}",
                "{{ application_no }} · {{ amount }}",
            ),
        },
    ),
    "application.reg_fee_cancelled": (
        [("APPLICANT", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আবেদন বাতিল: নিবন্ধন ফি দেওয়া হয়নি {{ application_no }}",
                "Application cancelled: registration fee not paid {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nনির্ধারিত সময়ের মধ্যে নিবন্ধন ফি পরিশোধ না করায় {{ application_no }} আবেদনটি বাতিল হয়েছে।",
                "Dear {{ recipient_name }},\n\nApplication {{ application_no }} was cancelled because the registration fee was not paid in time.",
            ),
            "IN_APP": Text(
                "আবেদন বাতিল {{ application_no }}",
                "Application cancelled {{ application_no }}",
                "নিবন্ধন ফি সময়মতো দেওয়া হয়নি।",
                "The registration fee was not paid in time.",
            ),
        },
    ),
    "application.decision_warning": (
        [("ZONE_ROLE:officer", ["IN_APP"]), ("ZONE_ROLE:cro", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "সিদ্ধান্তের সময় বাকি {{ days_left }} কার্যদিবস: {{ application_no }}",
                "{{ days_left }} working days left to decide: {{ application_no }}",
                "{{ application_no }} আবেদনের সিদ্ধান্ত {{ due_on }} তারিখের মধ্যে দিতে হবে (বিধি 4(3), {{ sla_days }} কার্যদিবস)।",
                "Application {{ application_no }} must be decided by {{ due_on }} (Rule 4(3), {{ sla_days }} working days).",
            ),
            "IN_APP": Text(
                "সিদ্ধান্তের সময় বাকি {{ days_left }} দিন: {{ application_no }}",
                "{{ days_left }} days left to decide: {{ application_no }}",
                "{{ due_on }}",
                "{{ due_on }}",
            ),
        },
    ),
    "application.decision_overdue": (
        [
            ("ZONE_ROLE:cro", ["EMAIL", "IN_APP"]),
            ("PERMISSION:settings.policies_manage", ["IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "সিদ্ধান্তের সময় পেরিয়েছে: {{ application_no }}",
                "Decision deadline passed: {{ application_no }}",
                "{{ application_no }} আবেদনের সিদ্ধান্তের শেষ দিন ছিল {{ due_on }}।",
                "The decision on application {{ application_no }} was due on {{ due_on }}.",
            ),
            "IN_APP": Text(
                "সিদ্ধান্তের সময় পেরিয়েছে: {{ application_no }}",
                "Decision deadline passed: {{ application_no }}",
                "{{ due_on }}",
                "{{ due_on }}",
            ),
        },
    ),
    "nid_limit.flagged": (
        [("ZONE_ROLE:cro", ["IN_APP"])],
        {
            "IN_APP": Text(
                "এনআইডি সীমা ছাড়িয়েছে: {{ application_no }}",
                "NID limit exceeded: {{ application_no }}",
                "মালিকের {{ count }}টি নিবন্ধন আছে; সীমা {{ limit }}টি।",
                "The owner holds {{ count }} registrations; the limit is {{ limit }}.",
            ),
        },
    ),
    "fitness.failed": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "ফিটনেস পরিদর্শনে ত্রুটি পাওয়া গেছে",
                "Defects found at the fitness inspection",
                "প্রিয় {{ recipient_name }},\n\nআপনার ই-রিকশার ফিটনেস পরিদর্শনে ({{ inspection_no }}) ত্রুটি পাওয়া গেছে। ত্রুটি নোটিশ ও পরবর্তী ধাপ পোর্টালে আছে; আগে ত্রুটি মেরামত করুন।",
                "Dear {{ recipient_name }},\n\nDefects were found at the fitness inspection ({{ inspection_no }}) of your e-rickshaw. The defect notice and the next step are in the portal; repair the defects first.",
            ),
            "IN_APP": Text(
                "ফিটনেস পরিদর্শনে ত্রুটি",
                "Fitness inspection failed",
                "{{ inspection_no }}",
                "{{ inspection_no }}",
            ),
        },
    ),
    "fitness.countersigned": (
        [("OWNER", ["IN_APP"])],
        {
            "IN_APP": Text(
                "ফিটনেস সনদ বৈধ হয়েছে",
                "Fitness certificate is valid",
                "সনদ নম্বর {{ cert_no }}",
                "Certificate {{ cert_no }}",
            ),
        },
    ),
    "registration.transferred": (
        [("OWNER", ["EMAIL", "IN_APP"]), ("NEW_OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "মালিকানা হস্তান্তর সম্পন্ন: {{ plate_no }}",
                "Ownership transferred: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} নম্বর প্লেটের ই-রিকশার মালিকানা হস্তান্তর সম্পন্ন হয়েছে। নিবন্ধন নম্বর: {{ registration_no }}।",
                "Dear {{ recipient_name }},\n\nThe ownership of the e-rickshaw with plate {{ plate_no }} has been transferred. Registration no.: {{ registration_no }}.",
            ),
            "IN_APP": Text(
                "মালিকানা হস্তান্তর: {{ plate_no }}",
                "Ownership transferred: {{ plate_no }}",
                "{{ registration_no }}",
                "{{ registration_no }}",
            ),
        },
    ),
    "invoice.created": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "চালান {{ invoice_no }}: {{ total }}",
                "Invoice {{ invoice_no }}: {{ total }}",
                'প্রিয় {{ recipient_name }},\n\n{{ invoice_kind }} বাবদ {{ total }} পরিশোধ করতে হবে। শেষ তারিখ: {{ due_date }}।\nচালান নম্বর: {{ invoice_no }}\n\nনাগরিক পোর্টালের "বকেয়া" পাতা থেকে পরিশোধ করুন।',
                'Dear {{ recipient_name }},\n\n{{ total }} is payable for: {{ invoice_kind }}. Last day to pay: {{ due_date }}.\nInvoice no.: {{ invoice_no }}\n\nPay from the "Dues" page of the citizen portal.',
            ),
            "IN_APP": Text(
                "চালান {{ invoice_no }}: {{ total }}",
                "Invoice {{ invoice_no }}: {{ total }}",
                "{{ invoice_kind }} · শেষ তারিখ {{ due_date }}",
                "{{ invoice_kind }} · due {{ due_date }}",
            ),
        },
    ),
    "payment.received": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পরিশোধ পাওয়া গেছে: {{ amount }} (রসিদ {{ receipt_no }})",
                "Payment received: {{ amount }} (receipt {{ receipt_no }})",
                'প্রিয় {{ recipient_name }},\n\n{{ invoice_no }} চালানের জন্য {{ amount }} পাওয়া গেছে ({{ channel }})। রসিদ নম্বর: {{ receipt_no }}।\n\nরসিদের পিডিএফ নাগরিক পোর্টালের "পরিশোধ" পাতা থেকে নামিয়ে নিন।',
                'Dear {{ recipient_name }},\n\nWe received {{ amount }} for invoice {{ invoice_no }} ({{ channel }}). Receipt no.: {{ receipt_no }}.\n\nDownload the receipt PDF from the "Payments" page of the citizen portal.',
            ),
            "IN_APP": Text(
                "পরিশোধ পাওয়া গেছে: {{ amount }}",
                "Payment received: {{ amount }}",
                "{{ invoice_no }} · রসিদ {{ receipt_no }}",
                "{{ invoice_no }} · receipt {{ receipt_no }}",
            ),
        },
    ),
    # X9.3: an officer changed a citizen account (told to the account itself)
    "citizen_account.contact_changed": (
        [("ACCOUNT_HOLDER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আপনার লগইন তথ্য বদলানো হয়েছে",
                "Your sign-in details were changed",
                "প্রিয় {{ recipient_name }},\n\n{{ city_short }} আপনার অ্যাকাউন্টের লগইন তথ্য ({{ changed }}) বদলে দিয়েছে। এটি আপনার জানা না থাকলে অবিলম্বে {{ city_short }}-এর সাথে যোগাযোগ করুন।",
                "Dear {{ recipient_name }},\n\n{{ city_short }} changed the sign-in details of your account ({{ changed }}). If you did not expect this, contact {{ city_short }} at once.",
            ),
            "IN_APP": Text(
                "লগইন তথ্য বদলানো হয়েছে",
                "Sign-in details changed",
                "{{ changed }}",
                "{{ changed }}",
            ),
        },
    ),
    "citizen_account.password_reset_by_officer": (
        [("ACCOUNT_HOLDER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পাসওয়ার্ড রিসেটের লিংক পাঠানো হয়েছে",
                "A password reset link was sent to you",
                "প্রিয় {{ recipient_name }},\n\n{{ city_short }}-এর একজন কর্মকর্তা আপনার অনুরোধে পাসওয়ার্ড রিসেটের লিংক পাঠিয়েছেন। লিংকটি ২৪ ঘণ্টা চলবে এবং একবারই ব্যবহার করা যাবে।",
                "Dear {{ recipient_name }},\n\nAn officer of {{ city_short }} sent you a password reset link. It works once and for 24 hours.",
            ),
            "IN_APP": Text(
                "পাসওয়ার্ড রিসেটের লিংক পাঠানো হয়েছে",
                "Password reset link sent",
                "২৪ ঘণ্টার মধ্যে একবার ব্যবহার করুন।",
                "Use it once within 24 hours.",
            ),
        },
    ),
    "citizen_account.locked": (
        [("ACCOUNT_HOLDER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আপনার অ্যাকাউন্ট লক করা হয়েছে",
                "Your account was locked",
                "প্রিয় {{ recipient_name }},\n\nআপনার অ্যাকাউন্টে প্রবেশ আপাতত বন্ধ করা হয়েছে। বিস্তারিত জানতে {{ city_short }}-এর সাথে যোগাযোগ করুন।",
                "Dear {{ recipient_name }},\n\nSign-in to your account has been blocked for now. Contact {{ city_short }} for details.",
            ),
            "IN_APP": Text(
                "অ্যাকাউন্ট লক করা হয়েছে",
                "Account locked",
                "যোগাযোগ করুন: {{ city_short }}।",
                "Contact {{ city_short }}.",
            ),
        },
    ),
    "citizen_account.unlocked": (
        [("ACCOUNT_HOLDER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আপনার অ্যাকাউন্ট আবার চালু হয়েছে",
                "Your account is open again",
                "প্রিয় {{ recipient_name }},\n\nআপনার অ্যাকাউন্টে আবার প্রবেশ করা যাবে।",
                "Dear {{ recipient_name }},\n\nYou can sign in to your account again.",
            ),
            "IN_APP": Text(
                "অ্যাকাউন্ট আনলক করা হয়েছে",
                "Account unlocked",
                "আবার প্রবেশ করতে পারবেন।",
                "You can sign in again.",
            ),
        },
    ),
    "citizen_account.password_set_by_officer": (
        [("ACCOUNT_HOLDER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "আপনার পাসওয়ার্ড বদলানো হয়েছে",
                "Your password was changed",
                "প্রিয় {{ recipient_name }},\n\n{{ city_short }}-এর একজন কর্মকর্তা আপনার অ্যাকাউন্টে একটি অস্থায়ী পাসওয়ার্ড দিয়েছেন; পরবর্তী লগইনে বদলাতে হবে। এটি আপনার জানা না থাকলে অবিলম্বে {{ city_short }}-এর সাথে যোগাযোগ করুন।",
                "Dear {{ recipient_name }},\n\nAn officer of {{ city_short }} set a temporary password on your account; you must change it at your next sign-in. If you did not expect this, contact {{ city_short }} at once.",
            ),
            "IN_APP": Text(
                "পাসওয়ার্ড বদলানো হয়েছে",
                "Password changed",
                "অস্থায়ী পাসওয়ার্ড দেওয়া হয়েছে।",
                "A temporary password was set.",
            ),
        },
    ),
    "citizen_account.signed_out_by_officer": (
        [("ACCOUNT_HOLDER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "সব ডিভাইস থেকে সাইন আউট করা হয়েছে",
                "You were signed out of all devices",
                "প্রিয় {{ recipient_name }},\n\n{{ city_short }}-এর একজন কর্মকর্তা আপনার অ্যাকাউন্টের সব সেশন শেষ করেছেন। আবার লগইন করুন।",
                "Dear {{ recipient_name }},\n\nAn officer of {{ city_short }} ended every open session of your account. Please sign in again.",
            ),
            "IN_APP": Text(
                "সব ডিভাইস থেকে সাইন আউট",
                "Signed out of all devices",
                "আবার লগইন করুন।",
                "Please sign in again.",
            ),
        },
    ),
    "payment.failed": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পরিশোধ সম্পন্ন হয়নি: {{ invoice_no }}",
                "Payment not completed: {{ invoice_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ invoice_no }} চালানের পরিশোধ ({{ payment_no }}) সম্পন্ন হয়নি ({{ reason }})। কোনো অর্থ কাটা গেলে {{ city_short }}-এর সাথে যোগাযোগ করুন; অন্যথায় আবার চেষ্টা করুন।",
                "Dear {{ recipient_name }},\n\nThe payment ({{ payment_no }}) for invoice {{ invoice_no }} was not completed ({{ reason }}). If money was deducted, contact {{ city_short }}; otherwise try again.",
            ),
            "IN_APP": Text(
                "পরিশোধ সম্পন্ন হয়নি: {{ invoice_no }}",
                "Payment not completed: {{ invoice_no }}",
                "{{ payment_no }} · {{ reason }}",
                "{{ payment_no }} · {{ reason }}",
            ),
        },
    ),
    "manufacturer.licence_expiring": (
        [("EVENT_ORGANISATION", ["EMAIL", "IN_APP"]), ("PERMISSION:chassis.manage", ["IN_APP"])],
        {
            "EMAIL": Text(
                "লাইসেন্সের মেয়াদ শেষ হচ্ছে: {{ manufacturer }}",
                "Licence ending soon: {{ manufacturer }}",
                "প্রিয় {{ recipient_name }},\n\n{{ manufacturer }} এর লাইসেন্স ({{ licence_no }}) আর {{ days_left }} দিন পরে, {{ valid_to }} তারিখে শেষ হবে। মেয়াদ শেষ হলে নতুন চেসিস যোগ বা জমা দেওয়া যাবে না। নবায়নের তথ্য {{ city_name }}-কে জানান।",
                "Dear {{ recipient_name }},\n\nThe licence of {{ manufacturer }} ({{ licence_no }}) ends in {{ days_left }} days, on {{ valid_to }}. After that no new chassis can be added or submitted. Please send the renewal to {{ city_name }}.",
            ),
            "IN_APP": Text(
                "লাইসেন্স শেষ হচ্ছে: {{ manufacturer }}",
                "Licence ending soon: {{ manufacturer }}",
                "{{ licence_no }} · {{ days_left }} · {{ valid_to }}",
                "{{ licence_no }} · {{ days_left }} · {{ valid_to }}",
            ),
        },
    ),
    "manufacturer.licence_expired": (
        [("EVENT_ORGANISATION", ["EMAIL", "IN_APP"]), ("PERMISSION:chassis.manage", ["IN_APP"])],
        {
            "EMAIL": Text(
                "লাইসেন্সের মেয়াদ শেষ: {{ manufacturer }}",
                "Licence expired: {{ manufacturer }}",
                "প্রিয় {{ recipient_name }},\n\n{{ manufacturer }} এর লাইসেন্স ({{ licence_no }}) {{ valid_to }} তারিখে শেষ হয়েছে। নতুন লাইসেন্সের তথ্য {{ city_name }}-কে জানানো না পর্যন্ত নতুন চেসিস যোগ বা জমা দেওয়া যাবে না।",
                "Dear {{ recipient_name }},\n\nThe licence of {{ manufacturer }} ({{ licence_no }}) ended on {{ valid_to }}. Until the new licence is recorded by {{ city_name }}, no new chassis can be added or submitted.",
            ),
            "IN_APP": Text(
                "লাইসেন্সের মেয়াদ শেষ: {{ manufacturer }}",
                "Licence expired: {{ manufacturer }}",
                "{{ licence_no }} · {{ valid_to }}",
                "{{ licence_no }} · {{ valid_to }}",
            ),
        },
    ),
    "chassis.batch_submitted": (
        [("PERMISSION:chassis.verify", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "চেসিস তালিকা জমা: {{ manufacturer }}",
                "Chassis list submitted: {{ manufacturer }}",
                "প্রিয় {{ recipient_name }},\n\n{{ manufacturer }} {{ count }}টি চেসিস জমা দিয়েছে (ব্যাচ {{ batch_no }})। যাচাই করুন।",
                "Dear {{ recipient_name }},\n\n{{ manufacturer }} submitted {{ count }} chassis (batch {{ batch_no }}). Please review.",
            ),
            "IN_APP": Text(
                "চেসিস তালিকা জমা: {{ manufacturer }}",
                "Chassis list submitted: {{ manufacturer }}",
                "{{ batch_no }} · {{ count }}",
                "{{ batch_no }} · {{ count }}",
            ),
        },
    ),
    "chassis.batch_verified": (
        [("PERMISSION:chassis.approve", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "চেসিস অনুমোদনের অপেক্ষায়: {{ manufacturer }}",
                "Chassis awaiting approval: {{ manufacturer }}",
                "প্রিয় {{ recipient_name }},\n\n{{ manufacturer }}-এর {{ count }}টি চেসিস যাচাই হয়েছে (ব্যাচ {{ batch_no }})। অনুমোদনের জন্য অপেক্ষায়।",
                "Dear {{ recipient_name }},\n\n{{ count }} chassis of {{ manufacturer }} are verified (batch {{ batch_no }}) and wait for your approval.",
            ),
            "IN_APP": Text(
                "চেসিস অনুমোদনের অপেক্ষায়: {{ manufacturer }}",
                "Chassis awaiting approval: {{ manufacturer }}",
                "{{ batch_no }} · {{ count }}",
                "{{ batch_no }} · {{ count }}",
            ),
        },
    ),
    "chassis.batch_reviewed": (
        [("EVENT_ORGANISATION", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "চেসিসের সিদ্ধান্ত: {{ decision }}",
                "Chassis decision: {{ decision }}",
                "প্রিয় {{ recipient_name }},\n\nব্যাচ {{ batch_no }}-এর {{ count }}টি চেসিস: {{ decision }}। {{ note }}",
                "Dear {{ recipient_name }},\n\n{{ count }} chassis of batch {{ batch_no }}: {{ decision }}. {{ note }}",
            ),
            "IN_APP": Text(
                "চেসিসের সিদ্ধান্ত: {{ decision }}",
                "Chassis decision: {{ decision }}",
                "{{ batch_no }} · {{ count }} · {{ note }}",
                "{{ batch_no }} · {{ count }} · {{ note }}",
            ),
        },
    ),
    "chassis.suspicious_attempt": (
        [
            ("PERMISSION:chassis.unfreeze", ["EMAIL", "IN_APP"]),
            ("PERMISSION:page.police_dashboard", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "চেসিস স্থগিত: {{ chassis_no }}",
                "Chassis frozen: {{ chassis_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ manufacturer }}-এর চেসিস {{ chassis_no }} স্থগিত করা হয়েছে। কারণ: {{ reason }}। যাচাই করে ব্যবস্থা নিন।",
                "Dear {{ recipient_name }},\n\nChassis {{ chassis_no }} of {{ manufacturer }} was frozen: {{ reason }}. Please check it.",
            ),
            "IN_APP": Text(
                "চেসিস স্থগিত: {{ chassis_no }}",
                "Chassis frozen: {{ chassis_no }}",
                "{{ manufacturer }} · {{ reason }}",
                "{{ manufacturer }} · {{ reason }}",
            ),
        },
    ),
    # ---- X16: a duplicate number while the "freeze on a duplicate" protection is off
    "chassis.duplicate_found": (
        [
            ("PERMISSION:chassis.unfreeze", ["EMAIL", "IN_APP"]),
            ("PERMISSION:page.police_dashboard", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "সদৃশ চেসিস নম্বর: {{ chassis_no }}",
                "Duplicate chassis number: {{ chassis_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ manufacturer }}-এর চেসিস {{ chassis_no }}: {{ reason }}। সুরক্ষাটি বন্ধ থাকায় চেসিসটি স্থগিত হয়নি। যাচাই করে ব্যবস্থা নিন।",
                "Dear {{ recipient_name }},\n\nChassis {{ chassis_no }} of {{ manufacturer }}: {{ reason }}. It was not frozen, because that protection is switched off. Please check it.",
            ),
            "IN_APP": Text(
                "সদৃশ চেসিস নম্বর: {{ chassis_no }}",
                "Duplicate chassis number: {{ chassis_no }}",
                "{{ manufacturer }} · {{ reason }} · স্থগিত হয়নি",
                "{{ manufacturer }} · {{ reason }} · not frozen",
            ),
        },
    ),
    # ---- X13.2: the chassis chip did not match; frozen after an inspection, not on the road (DSCC chassis officers and
    # Police are told, citizens never)
    "chassis.chip_mismatch": (
        [
            ("PERMISSION:chassis.unfreeze", ["EMAIL", "IN_APP"]),
            ("PERMISSION:page.police_dashboard", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "চেসিস চিপ মেলেনি: {{ chassis_no }}",
                "Chassis chip did not match: {{ chassis_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ manufacturer }}-এর চেসিস {{ chassis_no }}-এর চিপ যাচাইয়ে ব্যর্থ: {{ reason }}। {{ action }} যাচাই করে ব্যবস্থা নিন।",
                "Dear {{ recipient_name }},\n\nThe chip of chassis {{ chassis_no }} ({{ manufacturer }}) failed its check: {{ reason }}. {{ action }} Please check it.",
            ),
            "IN_APP": Text(
                "চেসিস চিপ মেলেনি: {{ chassis_no }}",
                "Chassis chip did not match: {{ chassis_no }}",
                "{{ reason }}",
                "{{ reason }}",
            ),
        },
    ),
    "chassis.protection_changed": (
        [
            ("PERMISSION:settings.dscc.chassis", ["EMAIL", "IN_APP"]),
            ("PERMISSION:chassis.manage", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "চেসিস সুরক্ষা বদলেছে: {{ setting }}",
                "Chassis protection changed: {{ setting }}",
                "প্রিয় {{ recipient_name }},\n\n{{ setting }}: {{ change }}। এখন বন্ধ আছে: {{ off }}।",
                "Dear {{ recipient_name }},\n\n{{ setting }}: {{ change }}. Now off: {{ off }}.",
            ),
            "IN_APP": Text(
                "চেসিস সুরক্ষা বদলেছে: {{ setting }}",
                "Chassis protection changed: {{ setting }}",
                "{{ change }} · বন্ধ: {{ off }}",
                "{{ change }} · off: {{ off }}",
            ),
        },
    ),
    "chassis.mismatch": (
        [
            ("PERMISSION:chassis.unfreeze", ["EMAIL", "IN_APP"]),
            ("PERMISSION:page.police_dashboard", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "যন্ত্রাংশ মেলেনি: {{ chassis_no }}",
                "Parts mismatch: {{ chassis_no }}",
                "প্রিয় {{ recipient_name }},\n\nপরিদর্শন {{ inspection_no }}-এ চেসিস {{ chassis_no }} ({{ manufacturer }})-এর যন্ত্রাংশ নথির সাথে মেলেনি: {{ reason }}।",
                "Dear {{ recipient_name }},\n\nAt inspection {{ inspection_no }} these parts of chassis {{ chassis_no }} ({{ manufacturer }}) did not match the record: {{ reason }}.",
            ),
            "IN_APP": Text(
                "যন্ত্রাংশ মেলেনি: {{ chassis_no }}",
                "Parts mismatch: {{ chassis_no }}",
                "{{ inspection_no }} · {{ reason }}",
                "{{ inspection_no }} · {{ reason }}",
            ),
        },
    ),
    "payment.reversed": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পরিশোধ বাতিল: {{ invoice_no }}",
                "Payment reversed: {{ invoice_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ invoice_no }} চালানের {{ amount }} পরিশোধ ({{ receipt_no }}) বাতিল করা হয়েছে। চালানটি আবার বকেয়া। কারণ: {{ reason }}",
                "Dear {{ recipient_name }},\n\nThe payment of {{ amount }} for invoice {{ invoice_no }} (receipt {{ receipt_no }}) was reversed; the invoice is due again. Reason: {{ reason }}",
            ),
            "IN_APP": Text(
                "পরিশোধ বাতিল: {{ invoice_no }}",
                "Payment reversed: {{ invoice_no }}",
                "{{ receipt_no }} · {{ reason }}",
                "{{ receipt_no }} · {{ reason }}",
            ),
        },
    ),
    "payment.mismatch": (
        [("PERMISSION:reconciliation.manage", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "পরিশোধে গরমিল: {{ payment_no }} ({{ reason }})",
                "Payment mismatch: {{ payment_no }} ({{ reason }})",
                "{{ payment_no }} ({{ invoice_no }}, {{ amount }}) নিয়ে গরমিল পাওয়া গেছে: {{ reason }}। পরিশোধের তালিকা থেকে যাচাই করুন।",
                "A mismatch was found for {{ payment_no }} ({{ invoice_no }}, {{ amount }}): {{ reason }}. Check it in the Payments list.",
            ),
            "IN_APP": Text(
                "পরিশোধে গরমিল: {{ payment_no }}",
                "Payment mismatch: {{ payment_no }}",
                "{{ reason }} · {{ invoice_no }}",
                "{{ reason }} · {{ invoice_no }}",
            ),
        },
    ),
    "renewal.due": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নবায়নের শেষ তারিখ {{ days_left }} দিন পরে: {{ plate_no }}",
                "Renewal due in {{ days_left }} days: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} ({{ registration_no }}) নম্বর প্লেটের {{ cycle_no }} নং বছরের নবায়ন ফি {{ amount }} {{ due_on }} তারিখের মধ্যে পরিশোধ করতে হবে এবং ফিটনেস সনদ থাকতে হবে। না হলে গাড়িটি চলাচলের অনুমতি হারাবে।",
                "Dear {{ recipient_name }},\n\nThe renewal fee of {{ amount }} for year {{ cycle_no }} of {{ plate_no }} ({{ registration_no }}) must be paid by {{ due_on }}, and the vehicle needs a valid fitness certificate. Otherwise it loses its right to operate.",
            ),
            "IN_APP": Text(
                "নবায়ন {{ days_left }} দিনের মধ্যে: {{ plate_no }}",
                "Renewal due in {{ days_left }} days: {{ plate_no }}",
                "{{ amount }} · শেষ তারিখ {{ due_on }}",
                "{{ amount }} · due {{ due_on }}",
            ),
        },
    ),
    "renewal.overdue": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নবায়ন বকেয়া: {{ plate_no }}",
                "Renewal overdue: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} ({{ registration_no }}) নম্বর প্লেটের {{ cycle_no }} নং বছরের নবায়ন {{ due_on }} তারিখে শেষ হয়েছে এবং এখনও সম্পন্ন হয়নি। বকেয়া: {{ amount }}। পরিশোধ ও ফিটনেস সনদ না হওয়া পর্যন্ত গাড়িটি চলাচলের উপযুক্ত নয়।",
                "Dear {{ recipient_name }},\n\nThe year {{ cycle_no }} renewal of {{ plate_no }} ({{ registration_no }}) was due on {{ due_on }} and is not complete. Amount due: {{ amount }}. Until it is paid and the vehicle has a valid fitness certificate it is not eligible to operate.",
            ),
            "IN_APP": Text(
                "নবায়ন বকেয়া: {{ plate_no }}",
                "Renewal overdue: {{ plate_no }}",
                "{{ amount }} · শেষ তারিখ ছিল {{ due_on }}",
                "{{ amount }} · was due {{ due_on }}",
            ),
        },
    ),
    "fitness.expired": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "ফিটনেস সনদের মেয়াদ শেষ: {{ cert_no }}",
                "Fitness certificate expired: {{ cert_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ফিটনেস সনদ {{ cert_no }} {{ valid_until }} তারিখে মেয়াদোত্তীর্ণ হয়েছে। নতুন ফিটনেস পরিদর্শন করান।",
                "Dear {{ recipient_name }},\n\nYour fitness certificate {{ cert_no }} expired on {{ valid_until }}. Please get a new fitness inspection.",
            ),
            "IN_APP": Text(
                "ফিটনেস সনদের মেয়াদ শেষ",
                "Fitness certificate expired",
                "{{ cert_no }}",
                "{{ cert_no }}",
            ),
        },
    ),
    "fitness.renewal_due": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "ফিটনেস সনদের মেয়াদ {{ days_left }} দিন পরে শেষ হবে: {{ cert_no }}",
                "Fitness certificate ends in {{ days_left }} days: {{ cert_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ফিটনেস সনদ {{ cert_no }} {{ valid_until }} তারিখে শেষ হবে। এরপর ই-রিকশা চলাচলের অনুমতি থাকবে না। অনুগ্রহ করে নবায়ন শুরু করুন: ফিটনেস ফি পরিশোধ করে পরিদর্শনের সময় নিন।",
                "Dear {{ recipient_name }},\n\nYour fitness certificate {{ cert_no }} ends on {{ valid_until }}. After that the e-rickshaw may not operate. Please renew it: pay the fitness fee and book an inspection.",
            ),
            "IN_APP": Text(
                "ফিটনেস নবায়ন করুন: {{ days_left }} দিন বাকি",
                "Renew your fitness: {{ days_left }} days left",
                "{{ cert_no }} · মেয়াদ শেষ {{ valid_until }}",
                "{{ cert_no }} · ends {{ valid_until }}",
            ),
        },
    ),
    "registration.life_ending": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নিবন্ধনের আয়ুষ্কাল শেষ হচ্ছে: {{ plate_no }}",
                "Registration reaching end of life: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} ({{ registration_no }}) নম্বর প্লেটের অর্থনৈতিক আয়ুষ্কাল {{ life_end }} তারিখে শেষ হবে। তখন নিবন্ধন ও প্লেট বাতিল হবে।",
                "Dear {{ recipient_name }},\n\nThe economic life of {{ plate_no }} ({{ registration_no }}) ends on {{ life_end }}. The registration and plate will then be cancelled.",
            ),
            "IN_APP": Text(
                "আয়ুষ্কাল শেষ হচ্ছে: {{ plate_no }}",
                "Reaching end of life: {{ plate_no }}",
                "{{ life_end }}",
                "{{ life_end }}",
            ),
        },
    ),
    "registration.cancelled": (
        [("OWNER", ["EMAIL", "IN_APP"]), *DSCC_OFFICERS],
        {
            "EMAIL": Text(
                "নিবন্ধন বাতিল: {{ plate_no }}",
                "Registration cancelled: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} নম্বর প্লেটের নিবন্ধন ({{ registration_no }}) বাতিল করা হয়েছে। কারণ: {{ reason }}।",
                "Dear {{ recipient_name }},\n\nThe registration ({{ registration_no }}) of plate {{ plate_no }} has been cancelled. Reason: {{ reason }}.",
            ),
            "IN_APP": Text(
                "নিবন্ধন বাতিল: {{ plate_no }}",
                "Registration cancelled: {{ plate_no }}",
                "{{ registration_no }} · কারণ: {{ reason }}",
                "{{ registration_no }} · Reason: {{ reason }}",
            ),
        },
    ),
    "registration.suspended": (
        [("OWNER", ["EMAIL", "IN_APP"]), *DSCC_OFFICERS],
        {
            "EMAIL": Text(
                "নিবন্ধন স্থগিত: {{ plate_no }}",
                "Registration suspended: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} নম্বর প্লেটের নিবন্ধন ({{ registration_no }}) স্থগিত করা হয়েছে। কারণ: {{ reason }}। সিটি কর্পোরেশন এটি পুনরায় সচল করতে পারে।",
                "Dear {{ recipient_name }},\n\nThe registration ({{ registration_no }}) of plate {{ plate_no }} has been suspended. Reason: {{ reason }}. The City Corporation can reinstate it.",
            ),
            "IN_APP": Text(
                "নিবন্ধন স্থগিত: {{ plate_no }}",
                "Registration suspended: {{ plate_no }}",
                "{{ registration_no }} · কারণ: {{ reason }}",
                "{{ registration_no }} · Reason: {{ reason }}",
            ),
        },
    ),
    "registration.reinstated": (
        [("OWNER", ["EMAIL", "IN_APP"]), *DSCC_OFFICERS],
        {
            "EMAIL": Text(
                "নিবন্ধন পুনরায় সচল: {{ plate_no }}",
                "Registration reinstated: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} নম্বর প্লেটের নিবন্ধন ({{ registration_no }}) পুনরায় সচল করা হয়েছে। কারণ: {{ reason }}।",
                "Dear {{ recipient_name }},\n\nThe registration ({{ registration_no }}) of plate {{ plate_no }} has been reinstated. Reason: {{ reason }}.",
            ),
            "IN_APP": Text(
                "নিবন্ধন পুনরায় সচল: {{ plate_no }}",
                "Registration reinstated: {{ plate_no }}",
                "{{ registration_no }} · কারণ: {{ reason }}",
                "{{ registration_no }} · Reason: {{ reason }}",
            ),
        },
    ),
    # ---------------------------------------------------------------- Enforcement (W10.1, X4.1)
    # OWNER is whoever pays; VEHICLE_OWNER is told only when somebody else pays. No SMS carries a
    # payment link (REVISION_X §9).
    "enforcement.case_filed": (
        [
            ("OWNER", ["EMAIL", "SMS", "IN_APP", "PUSH"]),
            ("VEHICLE_OWNER", ["EMAIL", "IN_APP", "PUSH"]),
        ],
        {
            "EMAIL": Text(
                "মামলা দায়ের: {{ case_no }}",
                "Case filed: {{ case_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলা দায়ের করা হয়েছে (অপরাধ: {{ offence_name }}, জরিমানা: {{ fine_amount }})। জরিমানা দেবেন: {{ payer_name }}। পরিশোধের শেষ তারিখ: {{ due_date }}।",
                "Dear {{ recipient_name }},\n\nCase {{ case_no }} has been filed (offence: {{ offence_name }}, fine: {{ fine_amount }}). To be paid by: {{ payer_name }}. Last day to pay: {{ due_date }}.",
            ),
            "IN_APP": Text(
                "মামলা দায়ের: {{ case_no }}",
                "Case filed: {{ case_no }}",
                "{{ offence_name }} · {{ fine_amount }} · দেবেন: {{ payer_name }}",
                "{{ offence_name }} · {{ fine_amount }} · payer: {{ payer_name }}",
            ),
            "PUSH": Text(
                "মামলা দায়ের: {{ case_no }}",
                "Case filed: {{ case_no }}",
                "{{ offence_name }} · {{ fine_amount }} · দেবেন: {{ payer_name }}",
                "{{ offence_name }} · {{ fine_amount }} · payer: {{ payer_name }}",
            ),
        },
    ),
    "enforcement.case_settled": (
        [("OWNER", ["EMAIL", "IN_APP", "PUSH"]), ("VEHICLE_OWNER", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "মামলা নিষ্পত্তি: {{ case_no }}",
                "Case settled: {{ case_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলা নিষ্পত্তি করা হয়েছে।",
                "Dear {{ recipient_name }},\n\nCase {{ case_no }} has been settled.",
            ),
            "IN_APP": Text(
                "মামলা নিষ্পত্তি: {{ case_no }}",
                "Case settled: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
            "PUSH": Text(
                "মামলা নিষ্পত্তি: {{ case_no }}",
                "Case settled: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
        },
    ),
    "enforcement.case_reopened": (
        [("OWNER", ["EMAIL", "IN_APP", "PUSH"]), ("VEHICLE_OWNER", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "মামলা আবার খোলা হয়েছে: {{ case_no }}",
                "Case reopened: {{ case_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলার জরিমানার পেমেন্ট ফেরত বা বাতিল হয়েছে, তাই মামলাটি আবার খোলা হয়েছে। পরবর্তী পদক্ষেপ মামলা কর্মকর্তা জানাবেন।",
                "Dear {{ recipient_name }},\n\nThe payment of the fine for case {{ case_no }} was reversed or refunded, so the case is open again. The case officer will decide the next step.",
            ),
            "IN_APP": Text(
                "মামলা আবার খোলা হয়েছে: {{ case_no }}",
                "Case reopened: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
            "PUSH": Text(
                "মামলা আবার খোলা হয়েছে: {{ case_no }}",
                "Case reopened: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
        },
    ),
    "enforcement.case_forwarded": (
        [("OWNER", ["EMAIL", "IN_APP", "PUSH"]), ("VEHICLE_OWNER", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "আদালতে পাঠানো: {{ case_no }}",
                "Case forwarded to court: {{ case_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলা আদালতে পাঠানো হয়েছে।",
                "Dear {{ recipient_name }},\n\nCase {{ case_no }} has been forwarded to court.",
            ),
            "IN_APP": Text(
                "আদালতে পাঠানো: {{ case_no }}",
                "Case forwarded to court: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
            "PUSH": Text(
                "আদালতে পাঠানো: {{ case_no }}",
                "Case forwarded to court: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
        },
    ),
    "enforcement.case_withdrawn": (
        [("OWNER", ["EMAIL", "IN_APP", "PUSH"]), ("VEHICLE_OWNER", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "মামলা প্রত্যাহার: {{ case_no }}",
                "Case withdrawn: {{ case_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলা প্রত্যাহার করা হয়েছে।",
                "Dear {{ recipient_name }},\n\nCase {{ case_no }} has been withdrawn.",
            ),
            "IN_APP": Text(
                "মামলা প্রত্যাহার: {{ case_no }}",
                "Case withdrawn: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
            "PUSH": Text(
                "মামলা প্রত্যাহার: {{ case_no }}",
                "Case withdrawn: {{ case_no }}",
                "{{ case_no }}",
                "{{ case_no }}",
            ),
        },
    ),
    "fine.due_reminder": (
        [
            ("OWNER", ["EMAIL", "SMS", "IN_APP", "PUSH"]),
            ("VEHICLE_OWNER", ["EMAIL", "IN_APP", "PUSH"]),
        ],
        {
            "EMAIL": Text(
                "জরিমানার অনুস্মারক: {{ case_no }}",
                "Fine reminder: {{ case_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলার জরিমানা ({{ fine_amount }}) এখনো অপরিশোধিত। জরিমানা দেবেন: {{ payer_name }}। পরিশোধের শেষ তারিখ: {{ due_date }}।",
                "Dear {{ recipient_name }},\n\nThe fine of case {{ case_no }} ({{ fine_amount }}) is still unpaid. To be paid by: {{ payer_name }}. Last day to pay: {{ due_date }}.",
            ),
            "IN_APP": Text(
                "জরিমানার অনুস্মারক: {{ case_no }}",
                "Fine reminder: {{ case_no }}",
                "{{ fine_amount }} · শেষ তারিখ {{ due_date }}",
                "{{ fine_amount }} · due {{ due_date }}",
            ),
            "PUSH": Text(
                "জরিমানার অনুস্মারক: {{ case_no }}",
                "Fine reminder: {{ case_no }}",
                "{{ fine_amount }} · শেষ তারিখ {{ due_date }}",
                "{{ fine_amount }} · due {{ due_date }}",
            ),
        },
    ),
    # ---------------------------------------------------------------- Accidents (W10.2)
    "accident.recorded": (
        [
            ("OWNER", ["EMAIL", "IN_APP"]),
            ("INVOLVED_DRIVER", ["EMAIL", "IN_APP"]),  # X4.2
            ("ZONE_ROLE:officer", ["EMAIL", "IN_APP"]),
            ("ZONE_ROLE:cro", ["IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "দুর্ঘটনা নথিভুক্ত: {{ accident_no }}",
                "Accident recorded: {{ accident_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ accident_no }} নম্বর দুর্ঘটনা নথিভুক্ত করা হয়েছে (যানবাহন: {{ vehicle_chassis }}, তারিখ: {{ accident_date }})।",
                "Dear {{ recipient_name }},\n\nAccident {{ accident_no }} has been recorded (vehicle: {{ vehicle_chassis }}, date: {{ accident_date }}).",
            ),
            "IN_APP": Text(
                "দুর্ঘটনা নথিভুক্ত: {{ accident_no }}",
                "Accident recorded: {{ accident_no }}",
                "{{ accident_no }} ({{ vehicle_chassis }})",
                "{{ accident_no }} ({{ vehicle_chassis }})",
            ),
        },
    ),
    # ---------------------------------------------------------------- Reports (W11.1)
    "export.ready": (
        [("EVENT_REQUESTER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "রপ্তানি প্রস্তুত: {{ export_id }}",
                "Export ready: {{ export_id }}",
                "প্রিয় {{ recipient_name }},\n\n{{ definition_name }} রিপোর্টের রপ্তানি ({{ format }}) প্রস্তুত। রিপোর্ট পৃষ্ঠা খুলুন: {{ link }}",
                "Dear {{ recipient_name }},\n\nThe {{ definition_name }} report export ({{ format }}) is ready. Open the report page: {{ link }}",
            ),
            "IN_APP": Text(
                "রপ্তানি প্রস্তুত: {{ export_id }}",
                "Export ready: {{ export_id }}",
                "{{ definition_name }} · {{ format }} · {{ link }}",
                "{{ definition_name }} · {{ format }} · {{ link }}",
            ),
        },
    ),
    "issuance.failed": (
        [("PERMISSION:registration.issue_documents", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নিবন্ধন ইস্যু ব্যর্থ: {{ application_no }}",
                "Issuance failed: {{ application_no }}",
                '{{ application_no }} আবেদনের নিবন্ধন ইস্যু করা যায়নি ({{ error }})। আবেদনের পাতা থেকে "ইস্যু আবার চেষ্টা করুন" চাপুন।',
                'The registration of application {{ application_no }} could not be issued ({{ error }}). Use "Retry issuance" on the application page.',
            ),
            "IN_APP": Text(
                "নিবন্ধন ইস্যু ব্যর্থ: {{ application_no }}",
                "Issuance failed: {{ application_no }}",
                "{{ error }}",
                "{{ error }}",
            ),
        },
    ),
    "appeal.letter_failed": (
        [("PERMISSION:appeal.decide", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "আপিলের চিঠি তৈরি হয়নি: {{ appeal_no }}",
                "Appeal letter not made: {{ appeal_no }}",
                "{{ application_no }} আবেদনের আপিল {{ appeal_no }}-এর সিদ্ধান্তের চিঠি তৈরি করা যায়নি। কারিগরি সহায়তা নিন।",
                "The decision letter of appeal {{ appeal_no }} (application {{ application_no }}) could not be made. Ask technical support.",
            ),
            "IN_APP": Text(
                "আপিলের চিঠি তৈরি হয়নি: {{ appeal_no }}",
                "Appeal letter not made: {{ appeal_no }}",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
            "PUSH": Text(
                "আপিলের চিঠি তৈরি হয়নি: {{ appeal_no }}",
                "Appeal letter not made: {{ appeal_no }}",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
        },
    ),
    "application.form_number_failed": (
        [("PERMISSION:registration.issue_documents", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "ফরম নম্বর ইস্যু হয়নি",
                "Form number not issued",
                "একটি আবেদনের ফরম ফি পরিশোধিত হয়েছে কিন্তু আবেদন নম্বর ইস্যু করা যায়নি ({{ error }})। কারিগরি সহায়তা নিন।",
                "A form fee is paid but the application number could not be issued ({{ error }}). Ask technical support.",
            ),
            "IN_APP": Text(
                "ফরম নম্বর ইস্যু হয়নি",
                "Form number not issued",
                "{{ error }}",
                "{{ error }}",
            ),
            "PUSH": Text(
                "ফরম নম্বর ইস্যু হয়নি",
                "Form number not issued",
                "{{ error }}",
                "{{ error }}",
            ),
        },
    ),
    "application.stage_resume_failed": (
        [("PERMISSION:registration.issue_documents", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "আবেদন {{ application_no }}: ফি-এর পরিবর্তন প্রয়োগ হয়নি",
                "Application {{ application_no }}: a fee change was not applied",
                "{{ application_no }} আবেদনের একটি ফি পরিশোধ বা বাতিল (রিভার্স) হয়েছে, কিন্তু আবেদনে তা প্রয়োগ করা যায়নি ({{ error }})। আবেদনটি এগিয়ে নেওয়ার আগে পেমেন্ট যাচাই করুন ও কারিগরি সহায়তা নিন।",
                "A fee of application {{ application_no }} was paid or reversed, but the application could not be updated ({{ error }}). Check the payment before moving the application on, and ask technical support.",
            ),
            "IN_APP": Text(
                "আবেদন {{ application_no }}: ফি-এর পরিবর্তন প্রয়োগ হয়নি",
                "Application {{ application_no }}: a fee change was not applied",
                "{{ error }}",
                "{{ error }}",
            ),
            "PUSH": Text(
                "আবেদন {{ application_no }}: ফি-এর পরিবর্তন প্রয়োগ হয়নি",
                "Application {{ application_no }}: a fee change was not applied",
                "{{ error }}",
                "{{ error }}",
            ),
        },
    ),
    "application.fitness_failed": (
        [("ZONE_ROLE:officer", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "ফিটনেসে অকৃতকার্য: {{ application_no }}",
                "Fitness failed: {{ application_no }}",
                "{{ application_no }} ({{ application_type }}) আবেদনটি ফিটনেস পরিদর্শনে অকৃতকার্য হয়েছে (পুলিশের নিয়ম অনুমোদন করলে পুনঃপরিদর্শন হতে পারে)। অঞ্চল: {{ zone_name }}।",
                "Application {{ application_no }} ({{ application_type }}) failed the fitness inspection (a re-inspection may follow if the Police rules allow it). Zone: {{ zone_name }}.",
            ),
            "IN_APP": Text(
                "ফিটনেসে অকৃতকার্য: {{ application_no }}",
                "Fitness failed: {{ application_no }}",
                "{{ zone_name }}",
                "{{ zone_name }}",
            ),
            "PUSH": Text(
                "ফিটনেসে অকৃতকার্য: {{ application_no }}",
                "Fitness failed: {{ application_no }}",
                "{{ zone_name }}",
                "{{ zone_name }}",
            ),
        },
    ),
    "issuance.documents_failed": (
        [("PERMISSION:registration.issue_documents", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "নিবন্ধনের কাগজ তৈরি হয়নি: {{ registration_no }}",
                "Registration documents not made: {{ registration_no }}",
                "{{ registration_no }} নিবন্ধনের কাগজ তৈরি করা যায়নি ({{ error }})। যানবাহনের পাতা থেকে আবার তৈরি করুন।",
                "The documents of registration {{ registration_no }} could not be made ({{ error }}). Make them again from the vehicle page.",
            ),
            "IN_APP": Text(
                "নিবন্ধনের কাগজ তৈরি হয়নি: {{ registration_no }}",
                "Registration documents not made: {{ registration_no }}",
                "{{ error }}",
                "{{ error }}",
            ),
            "PUSH": Text(
                "নিবন্ধনের কাগজ তৈরি হয়নি: {{ registration_no }}",
                "Registration documents not made: {{ registration_no }}",
                "{{ error }}",
                "{{ error }}",
            ),
        },
    ),
    "rejection.letter_failed": (
        [("PERMISSION:registration.reject", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "প্রত্যাখ্যানের চিঠি তৈরি হয়নি: {{ application_no }}",
                "Rejection letter not made: {{ application_no }}",
                "{{ application_no }} আবেদনের প্রত্যাখ্যানের চিঠি তৈরি করা যায়নি। কারিগরি সহায়তা নিন।",
                "The rejection letter of application {{ application_no }} could not be made. Ask technical support.",
            ),
            "IN_APP": Text(
                "প্রত্যাখ্যানের চিঠি তৈরি হয়নি: {{ application_no }}",
                "Rejection letter not made: {{ application_no }}",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
            "PUSH": Text(
                "প্রত্যাখ্যানের চিঠি তৈরি হয়নি: {{ application_no }}",
                "Rejection letter not made: {{ application_no }}",
                "{{ application_no }}",
                "{{ application_no }}",
            ),
        },
    ),
    "notify.daily_cap_near": (
        [("PERMISSION:notification.log_view", ["IN_APP"])],
        {
            "IN_APP": Text(
                "ইমেইলের দৈনিক সীমা প্রায় শেষ",
                "Daily email cap almost reached",
                "আজ {{ sent }}টি ইমেইল পাঠানো হয়েছে; সীমা {{ cap }}টি।",
                "{{ sent }} emails sent today; the cap is {{ cap }}.",
            ),
        },
    ),
    # X3.1: the shared licence record (every kind); SMS defaults come with X8.2
    "licence.expiring": (
        [("APPLICANT", ["EMAIL", "IN_APP"]), ("EVENT_ORGANISATION", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "লাইসেন্সের মেয়াদ শেষ হচ্ছে: {{ licence_no }}",
                "Licence ending soon: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার {{ licence_kind }} ({{ licence_no }}) আর {{ days_left }} দিন পরে, {{ valid_until }} তারিখে শেষ হবে। সময়মতো নবায়ন করুন; বিস্তারিত পোর্টালে দেখুন।",
                "Dear {{ recipient_name }},\n\nYour {{ licence_kind }} ({{ licence_no }}) ends in {{ days_left }} days, on {{ valid_until }}. Please renew it in time; see the portal for details.",
            ),
            "IN_APP": Text(
                "লাইসেন্সের মেয়াদ শেষ হচ্ছে: {{ licence_no }}",
                "Licence ending soon: {{ licence_no }}",
                "{{ licence_kind }} · {{ days_left }} · {{ valid_until }}",
                "{{ licence_kind }} · {{ days_left }} · {{ valid_until }}",
            ),
        },
    ),
    "licence.expired": (
        [
            ("APPLICANT", ["EMAIL", "IN_APP"]),
            ("EVENT_ORGANISATION", ["EMAIL", "IN_APP"]),
            ("PERMISSION:licence.suspend", ["IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "লাইসেন্সের মেয়াদ শেষ: {{ licence_no }}",
                "Licence expired: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ licence_kind }} ({{ licence_no }}) এর মেয়াদ {{ valid_until }} তারিখে শেষ হয়েছে। নবায়ন না হওয়া পর্যন্ত এটি বৈধ নয়।",
                "Dear {{ recipient_name }},\n\nThe {{ licence_kind }} ({{ licence_no }}) ended on {{ valid_until }}. It is not valid until it is renewed.",
            ),
            "IN_APP": Text(
                "লাইসেন্সের মেয়াদ শেষ: {{ licence_no }}",
                "Licence expired: {{ licence_no }}",
                "{{ licence_kind }} · {{ valid_until }}",
                "{{ licence_kind }} · {{ valid_until }}",
            ),
        },
    ),
    "licence.suspended": (
        [
            ("APPLICANT", ["EMAIL", "SMS", "IN_APP"]),
            ("EVENT_ORGANISATION", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "লাইসেন্স স্থগিত: {{ licence_no }}",
                "Licence suspended: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ licence_kind }} ({{ licence_no }}) স্থগিত করা হয়েছে। পুনর্বহাল না হওয়া পর্যন্ত এটি বৈধ নয়।\n\nকারণ: {{ reason }}",
                "Dear {{ recipient_name }},\n\nThe {{ licence_kind }} ({{ licence_no }}) has been suspended. It is not valid until it is reinstated.\n\nReason: {{ reason }}",
            ),
            "IN_APP": Text(
                "লাইসেন্স স্থগিত: {{ licence_no }}",
                "Licence suspended: {{ licence_no }}",
                "{{ licence_kind }} · {{ reason }}",
                "{{ licence_kind }} · {{ reason }}",
            ),
        },
    ),
    "licence.reinstated": (
        [
            ("APPLICANT", ["EMAIL", "SMS", "IN_APP"]),
            ("EVENT_ORGANISATION", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "লাইসেন্স পুনর্বহাল: {{ licence_no }}",
                "Licence reinstated: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ licence_kind }} ({{ licence_no }}) পুনর্বহাল করা হয়েছে।\n\nকারণ: {{ reason }}",
                "Dear {{ recipient_name }},\n\nThe {{ licence_kind }} ({{ licence_no }}) has been reinstated.\n\nReason: {{ reason }}",
            ),
            "IN_APP": Text(
                "লাইসেন্স পুনর্বহাল: {{ licence_no }}",
                "Licence reinstated: {{ licence_no }}",
                "{{ licence_kind }} · {{ reason }}",
                "{{ licence_kind }} · {{ reason }}",
            ),
        },
    ),
    "licence.cancelled": (
        [
            ("APPLICANT", ["EMAIL", "SMS", "IN_APP"]),
            ("EVENT_ORGANISATION", ["EMAIL", "IN_APP"]),
        ],
        {
            "EMAIL": Text(
                "লাইসেন্স বাতিল: {{ licence_no }}",
                "Licence cancelled: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ licence_kind }} ({{ licence_no }}) বাতিল করা হয়েছে।\n\nকারণ: {{ reason }}",
                "Dear {{ recipient_name }},\n\nThe {{ licence_kind }} ({{ licence_no }}) has been cancelled.\n\nReason: {{ reason }}",
            ),
            "IN_APP": Text(
                "লাইসেন্স বাতিল: {{ licence_no }}",
                "Licence cancelled: {{ licence_no }}",
                "{{ licence_kind }} · {{ reason }}",
                "{{ licence_kind }} · {{ reason }}",
            ),
        },
    ),
    # X3.3: exams and visits of licence applications (SMS is a key event, REVISION_X §9)
    "appointment.scheduled": (
        [
            ("APPLICANT", ["EMAIL", "SMS", "IN_APP", "PUSH"]),
            ("ASSIGNED_OFFICERS", ["EMAIL", "IN_APP", "PUSH"]),
        ],
        {
            "EMAIL": Text(
                "অ্যাপয়েন্টমেন্ট নির্ধারিত: {{ application_no }}",
                "Appointment set: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার আবেদন {{ application_no }}-এর {{ purpose }} {{ scheduled_on }} {{ start_time }}, {{ place_name }}-এ নির্ধারিত হয়েছে।",
                "Dear {{ recipient_name }},\n\nThe {{ purpose }} for application {{ application_no }} is set for {{ scheduled_on }} {{ start_time }}, {{ place_name }}.",
            ),
            "IN_APP": Text(
                "অ্যাপয়েন্টমেন্ট নির্ধারিত: {{ application_no }}",
                "Appointment set: {{ application_no }}",
                "{{ purpose }} · {{ scheduled_on }} {{ start_time }}, {{ place_name }}",
                "{{ purpose }} · {{ scheduled_on }} {{ start_time }}, {{ place_name }}",
            ),
            "PUSH": Text(
                "অ্যাপয়েন্টমেন্ট নির্ধারিত",
                "Appointment set",
                "অ্যাপয়েন্টমেন্ট নির্ধারিত: {{ scheduled_on }} {{ start_time }}",
                "Appointment set: {{ scheduled_on }} {{ start_time }}",
            ),
        },
    ),
    "appointment.changed": (
        [
            ("APPLICANT", ["EMAIL", "SMS", "IN_APP", "PUSH"]),
            ("ASSIGNED_OFFICERS", ["EMAIL", "IN_APP", "PUSH"]),
        ],
        {
            "EMAIL": Text(
                "অ্যাপয়েন্টমেন্টের সময় বদলেছে: {{ application_no }}",
                "Appointment moved: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার আবেদন {{ application_no }}-এর {{ purpose }}-এর নতুন সময়: {{ scheduled_on }} {{ start_time }}, {{ place_name }}।",
                "Dear {{ recipient_name }},\n\nThe new time of the {{ purpose }} for application {{ application_no }}: {{ scheduled_on }} {{ start_time }}, {{ place_name }}.",
            ),
            "IN_APP": Text(
                "অ্যাপয়েন্টমেন্টের সময় বদলেছে: {{ application_no }}",
                "Appointment moved: {{ application_no }}",
                "{{ purpose }} · {{ scheduled_on }} {{ start_time }}, {{ place_name }}",
                "{{ purpose }} · {{ scheduled_on }} {{ start_time }}, {{ place_name }}",
            ),
            "PUSH": Text(
                "অ্যাপয়েন্টমেন্টের সময় বদলেছে",
                "Appointment moved",
                "অ্যাপয়েন্টমেন্টের সময় বদলেছে: {{ scheduled_on }} {{ start_time }}",
                "Appointment moved: {{ scheduled_on }} {{ start_time }}",
            ),
        },
    ),
    "appointment.cancelled": (
        [
            ("APPLICANT", ["EMAIL", "SMS", "IN_APP", "PUSH"]),
            ("ASSIGNED_OFFICERS", ["EMAIL", "IN_APP", "PUSH"]),
        ],
        {
            "EMAIL": Text(
                "অ্যাপয়েন্টমেন্ট বাতিল: {{ application_no }}",
                "Appointment cancelled: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার আবেদন {{ application_no }}-এর {{ scheduled_on }} {{ start_time }}, {{ place_name }}-এর {{ purpose }} বাতিল হয়েছে।",
                "Dear {{ recipient_name }},\n\nThe {{ purpose }} of application {{ application_no }} on {{ scheduled_on }} {{ start_time }}, {{ place_name }} is cancelled.",
            ),
            "IN_APP": Text(
                "অ্যাপয়েন্টমেন্ট বাতিল: {{ application_no }}",
                "Appointment cancelled: {{ application_no }}",
                "{{ purpose }} · {{ scheduled_on }} {{ start_time }}, {{ place_name }}",
                "{{ purpose }} · {{ scheduled_on }} {{ start_time }}, {{ place_name }}",
            ),
            "PUSH": Text(
                "অ্যাপয়েন্টমেন্ট বাতিল",
                "Appointment cancelled",
                "অ্যাপয়েন্টমেন্ট বাতিল: {{ scheduled_on }} {{ start_time }}",
                "Appointment cancelled: {{ scheduled_on }} {{ start_time }}",
            ),
        },
    ),
    # X3.4: licence committees (members only; not a key SMS event, REVISION_X §9)
    "committee.round_opened": (
        [("COMMITTEE_MEMBERS", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "কমিটির পর্যালোচনা: {{ application_no }}",
                "Committee review: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ committee_name }}-এ আবেদন {{ application_no }}-এর পর্যায় {{ round_no }} ভোটের জন্য খোলা হয়েছে।",
                "Dear {{ recipient_name }},\n\nRound {{ round_no }} of application {{ application_no }} is open for votes in the {{ committee_name }}.",
            ),
            "IN_APP": Text(
                "ভোটের জন্য আবেদন {{ application_no }}",
                "Application {{ application_no }} awaits votes",
                "{{ committee_name }} · পর্যায় {{ round_no }}",
                "{{ committee_name }} · round {{ round_no }}",
            ),
            "PUSH": Text(
                "কমিটির পর্যালোচনা",
                "Committee review",
                "ভোটের জন্য আবেদন {{ application_no }}",
                "Application {{ application_no }} awaits your vote",
            ),
        },
    ),
    "committee.decided": (
        [("COMMITTEE_MEMBERS", ["EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "কমিটির সিদ্ধান্ত: {{ application_no }}",
                "Committee decision: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআবেদন {{ application_no }}-এর পর্যায় {{ round_no }}-এ সভাপতির সিদ্ধান্ত: {{ decision }}।",
                "Dear {{ recipient_name }},\n\nThe chair {{ decision }} application {{ application_no }} in round {{ round_no }}.",
            ),
            "IN_APP": Text(
                "সিদ্ধান্ত হয়েছে: {{ application_no }}",
                "Decided: {{ application_no }}",
                "{{ committee_name }} · {{ decision }}",
                "{{ committee_name }} · {{ decision }}",
            ),
            "PUSH": Text(
                "কমিটির সিদ্ধান্ত",
                "Committee decision",
                "{{ application_no }}: {{ decision }}",
                "{{ application_no }}: {{ decision }}",
            ),
        },
    ),
    "manufacturer.decided": (  # X5.2: by SMS; the e-mail is the application's own message
        [("APPLICANT", ["SMS"])],
        {},  # the text of the message is in sms_texts.py (X8.2)
    ),
    "manufacturer.fee_due": (
        [("APPLICANT", ["EMAIL", "SMS", "IN_APP"])],
        {
            "EMAIL": Text(
                "লাইসেন্স ফি পরিশোধ করুন: {{ application_no }}",
                "Pay the licence fee: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ company }}-এর আবেদন {{ application_no }} অনুমোদিত হয়েছে। লাইসেন্স ফি {{ amount }} পরিশোধ করুন।",
                "Dear {{ recipient_name }},\n\nApplication {{ application_no }} of {{ company }} is approved. Pay the licence fee of {{ amount }}.",
            ),
            "IN_APP": Text(
                "লাইসেন্স ফি বাকি: {{ application_no }}",
                "Licence fee due: {{ application_no }}",
                "{{ amount }}",
                "{{ amount }}",
            ),
        },
    ),
    "manufacturer.awaiting_issue": (
        [("PERMISSION:manufacturer.issue_licence", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "লাইসেন্স ইস্যুর অপেক্ষায়: {{ application_no }}",
                "Waiting for issue: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ company }}-এর আবেদন {{ application_no }}-এর লাইসেন্স ফি পরিশোধিত। লাইসেন্স ইস্যু করুন।",
                "Dear {{ recipient_name }},\n\nThe licence fee of application {{ application_no }} ({{ company }}) is paid. Issue the licence.",
            ),
            "IN_APP": Text(
                "ইস্যুর অপেক্ষায়: {{ application_no }}",
                "Waiting for issue: {{ application_no }}",
                "{{ company }}",
                "{{ company }}",
            ),
        },
    ),
    "manufacturer.licence_issued": (
        [("APPLICANT", ["EMAIL", "SMS", "IN_APP"]), ("EVENT_ORGANISATION", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "প্রস্তুতকারক লাইসেন্স ইস্যু হয়েছে: {{ licence_no }}",
                "Manufacturer licence issued: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ company }}-এর প্রস্তুতকারক লাইসেন্স {{ licence_no }} ইস্যু হয়েছে। প্রতিষ্ঠানের পোর্টাল লগইনের লিংক {{ login_email }} ঠিকানায় পাঠানো হয়েছে।",
                "Dear {{ recipient_name }},\n\nManufacturer licence {{ licence_no }} of {{ company }} has been issued. The link to set up the company's portal login was sent to {{ login_email }}.",
            ),
            "IN_APP": Text(
                "লাইসেন্স ইস্যু: {{ licence_no }}",
                "Licence issued: {{ licence_no }}",
                "{{ company }}",
                "{{ company }}",
            ),
        },
    ),
    "manufacturer.model_decided": (  # X5.3
        [("EVENT_ORGANISATION", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "মডেল আবেদনের সিদ্ধান্ত: {{ application_no }}",
                "Model application decided: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ company }}-এর মডেল আবেদন {{ application_no }} ({{ model_name }}): কমিটির সিদ্ধান্ত {{ decision }}। বিস্তারিত প্রস্তুতকারক পোর্টালে দেখুন।",
                "Dear {{ recipient_name }},\n\nModel application {{ application_no }} ({{ model_name }}) of {{ company }}: the committee {{ decision }} it. See the manufacturer portal for details.",
            ),
            "IN_APP": Text(
                "মডেল আবেদনের সিদ্ধান্ত: {{ application_no }}",
                "Model application decided: {{ application_no }}",
                "{{ model_name }}: {{ decision }}",
                "{{ model_name }}: {{ decision }}",
            ),
        },
    ),
    "manufacturer.model_licensed": (
        [("EVENT_ORGANISATION", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "মডেল অনুমোদিত: {{ model_name }}",
                "Model approved: {{ model_name }}",
                "প্রিয় {{ recipient_name }},\n\n{{ company }}-এর আবেদন {{ application_no }} অনুমোদিত হয়েছে। মডেল {{ model_name }}-এর জন্য {{ quota }}টি যানবাহনের অনুমোদন যোগ হয়েছে (লাইসেন্স {{ licence_no }})।",
                "Dear {{ recipient_name }},\n\nApplication {{ application_no }} of {{ company }} is approved. {{ quota }} vehicles of the model {{ model_name }} are now allowed (licence {{ licence_no }}).",
            ),
            "IN_APP": Text(
                "মডেল অনুমোদিত: {{ model_name }}",
                "Model approved: {{ model_name }}",
                "অনুমোদিত সংখ্যা: {{ quota }}",
                "Number approved: {{ quota }}",
            ),
        },
    ),
    # ---- X6.1: the driving licence (the learner permit). SMS is a key event (REVISION_X §9):
    # the fee is due, the application came back, the permit is issued.
    "driving.fee_due": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "শিক্ষানবিশ ফি পরিশোধের আহ্বান: {{ application_no }}",
                "Learner permit fee due: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার শিক্ষানবিশ অনুমতিপত্রের আবেদন {{ application_no }} এর জন্য {{ due_on }} তারিখের মধ্যে {{ fee_amount }} টাকা ফি পরিশোধ করতে হবে। পোর্টালে ফি পরিশোধ করলেই যাচাই শুরু হবে।",
                "Dear {{ recipient_name }},\n\nThe learner permit application {{ application_no }} needs a fee of {{ fee_amount }} by {{ due_on }}. Pay it in the portal and the verification begins.",
            ),
            "IN_APP": Text(
                "শিক্ষানবিশ ফি দিতে হবে: {{ application_no }}",
                "Learner permit fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
            "PUSH": Text(
                "শিক্ষানবিশ ফি দিতে হবে: {{ application_no }}",
                "Learner permit fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
        },
    ),
    "driving.returned": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "শিক্ষানবিশ আবেদন ফেরত: {{ application_no }}",
                "Learner permit application returned: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার শিক্ষানবিশ অনুমতিপত্রের আবেদন {{ application_no }} ফেরত দেওয়া হয়েছে। কারণ: {{ reason }}। সংশোধন করে আবার জমা দিন।",
                "Dear {{ recipient_name }},\n\nYour learner permit application {{ application_no }} was returned. Reason: {{ reason }}. Please correct it and submit again.",
            ),
            "IN_APP": Text(
                "আবেদন ফেরত: {{ application_no }}",
                "Application returned: {{ application_no }}",
                "{{ reason }}",
                "{{ reason }}",
            ),
            "PUSH": Text(
                "আবেদন ফেরত: {{ application_no }}",
                "Application returned: {{ application_no }}",
                "{{ reason }}",
                "{{ reason }}",
            ),
        },
    ),
    "driving.approved": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "শিক্ষানবিশ অনুমতিপত্র ইস্যু: {{ licence_no }}",
                "Learner permit issued: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার শিক্ষানবিশ অনুমতিপত্র ({{ licence_no }}) ইস্যু হয়েছে। এর মেয়াদ {{ valid_until }}। এটি শুধু শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না।",
                "Dear {{ recipient_name }},\n\nYour learner permit ({{ licence_no }}) has been issued, valid until {{ valid_until }}. It is for learning only; passengers may not be carried on the road.",
            ),
            "IN_APP": Text(
                "শিক্ষানবিশ অনুমতিপত্র ইস্যু: {{ licence_no }}",
                "Learner permit issued: {{ licence_no }}",
                "মেয়াদ {{ valid_until }} · শুধু শেখার জন্য",
                "Valid until {{ valid_until }} · for learning only",
            ),
            "PUSH": Text(
                "শিক্ষানবিশ অনুমতিপত্র ইস্যু: {{ licence_no }}",
                "Learner permit issued: {{ licence_no }}",
                "মেয়াদ {{ valid_until }} · শুধু শেখার জন্য",
                "Valid until {{ valid_until }} · for learning only",
            ),
        },
    ),
    # ---- X6.2: the driving exam result. SMS is a key event (REVISION_X §9: the exam result).
    "driving.exam_result": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "ড্রাইভিং পরীক্ষার ফলাফল: {{ application_no }}",
                "Driving exam result: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ড্রাইভিং পরীক্ষার ফলাফল: {{ exam_outcome }} (সুযোগ {{ attempt_no }} নম্বর)।{% if next_attempt_on %} বাকি সুযোগ {{ attempts_left }}। পরবর্তী সুযোগ {{ next_attempt_on }} তারিখে নেওয়া যাবে।{% endif %}",
                "Dear {{ recipient_name }},\n\nYour driving exam result: {{ exam_outcome }} (attempt {{ attempt_no }}).{% if next_attempt_on %} Attempts left: {{ attempts_left }}. The next attempt may be taken on {{ next_attempt_on }}.{% endif %}",
            ),
            "IN_APP": Text(
                "পরীক্ষার ফলাফল: {{ exam_outcome }}",
                "Exam result: {{ exam_outcome }}",
                "{{ application_no }}{% if next_attempt_on %} · বাকি সুযোগ {{ attempts_left }} · পরবর্তী সুযোগ {{ next_attempt_on }}{% endif %}",
                "{{ application_no }}{% if next_attempt_on %} · attempts left: {{ attempts_left }} · next attempt {{ next_attempt_on }}{% endif %}",
            ),
            "PUSH": Text(
                "পরীক্ষার ফলাফল: {{ exam_outcome }}",
                "Exam result: {{ exam_outcome }}",
                "{{ application_no }}{% if next_attempt_on %} · বাকি সুযোগ {{ attempts_left }} · পরবর্তী সুযোগ {{ next_attempt_on }}{% endif %}",
                "{{ application_no }}{% if next_attempt_on %} · attempts left: {{ attempts_left }} · next attempt {{ next_attempt_on }}{% endif %}",
            ),
        },
    ),
    # ---- X6.3: the driving licence fee and the driving licence itself. SMS is a key event
    # (REVISION_X §9: "licence issued").
    "driving.licence_fee_due": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "ড্রাইভিং লাইসেন্স ফি পরিশোধের আহ্বান: {{ application_no }}",
                "Driving licence fee due: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ড্রাইভিং লাইসেন্সের আবেদন {{ application_no }} এর জন্য {{ due_on }} তারিখের মধ্যে {{ fee_amount }} টাকা ফি পরিশোধ করতে হবে। পোর্টালে ফি পরিশোধ করলে লাইসেন্স ইস্যুর সিদ্ধান্ত নেওয়া হবে।",
                "Dear {{ recipient_name }},\n\nThe driving licence application {{ application_no }} needs a fee of {{ fee_amount }} by {{ due_on }}. Pay it in the portal and the licence decision follows.",
            ),
            "IN_APP": Text(
                "ড্রাইভিং লাইসেন্স ফি দিতে হবে: {{ application_no }}",
                "Driving licence fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
            "PUSH": Text(
                "ড্রাইভিং লাইসেন্স ফি দিতে হবে: {{ application_no }}",
                "Driving licence fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
        },
    ),
    "driving.licence_issued": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "ড্রাইভিং লাইসেন্স ইস্যু: {{ licence_no }}",
                "Driving licence issued: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার ড্রাইভিং লাইসেন্স ({{ licence_no }}) ইস্যু হয়েছে। এর মেয়াদ {{ valid_until }}।",
                "Dear {{ recipient_name }},\n\nYour driving licence ({{ licence_no }}) has been issued, valid until {{ valid_until }}.",
            ),
            "IN_APP": Text(
                "ড্রাইভিং লাইসেন্স ইস্যু: {{ licence_no }}",
                "Driving licence issued: {{ licence_no }}",
                "মেয়াদ {{ valid_until }}",
                "Valid until {{ valid_until }}",
            ),
            "PUSH": Text(
                "ড্রাইভিং লাইসেন্স ইস্যু: {{ licence_no }}",
                "Driving licence issued: {{ licence_no }}",
                "মেয়াদ {{ valid_until }}",
                "Valid until {{ valid_until }}",
            ),
        },
    ),
    # ---- X7.1: the garage and charging point licence application. SMS is a key event
    # (REVISION_X §9: the fee is due, the application came back).
    "garage.fee_due": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "গ্যারেজ লাইসেন্স ফি পরিশোধের আহ্বান: {{ application_no }}",
                "Garage licence fee due: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার গ্যারেজ ও চার্জিং লাইসেন্সের আবেদন {{ application_no }} এর জন্য {{ due_on }} তারিখের মধ্যে {{ fee_amount }} টাকা ফি পরিশোধ করতে হবে। পোর্টালে ফি পরিশোধ করলে ফরম খুলবে।",
                "Dear {{ recipient_name }},\n\nThe garage and charging licence application {{ application_no }} needs a fee of {{ fee_amount }} by {{ due_on }}. Pay it in the portal and the form opens.",
            ),
            "IN_APP": Text(
                "গ্যারেজ লাইসেন্স ফি দিতে হবে: {{ application_no }}",
                "Garage licence fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
            "PUSH": Text(
                "গ্যারেজ লাইসেন্স ফি দিতে হবে: {{ application_no }}",
                "Garage licence fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
        },
    ),
    "garage.returned": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "গ্যারেজ আবেদন ফেরত: {{ application_no }}",
                "Garage application returned: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার গ্যারেজ ও চার্জিং লাইসেন্সের আবেদন {{ application_no }} ফেরত দেওয়া হয়েছে। কারণ: {{ reason }}। সংশোধন করে আবার জমা দিন।",
                "Dear {{ recipient_name }},\n\nYour garage and charging licence application {{ application_no }} was returned. Reason: {{ reason }}. Please correct it and submit again.",
            ),
            "IN_APP": Text(
                "আবেদন ফেরত: {{ application_no }}",
                "Application returned: {{ application_no }}",
                "{{ reason }}",
                "{{ reason }}",
            ),
            "PUSH": Text(
                "আবেদন ফেরত: {{ application_no }}",
                "Application returned: {{ application_no }}",
                "{{ reason }}",
                "{{ reason }}",
            ),
        },
    ),
    "garage.approved": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "গ্যারেজ আবেদন যাচাই সম্পন্ন: {{ application_no }}",
                "Garage application verified: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার গ্যারেজ ও চার্জিং লাইসেন্সের আবেদন {{ application_no }} ({{ licence_kind }}) যাচাই সম্পন্ন হয়েছে। এখন প্রতিষ্ঠান পরিদর্শনের অপেক্ষায়। পরিদর্শনের দিন আপনাকে জানানো হবে।",
                "Dear {{ recipient_name }},\n\nYour garage and charging licence application {{ application_no }} ({{ licence_kind }}) has been verified. The site visit comes next; you will be told the day.",
            ),
            "IN_APP": Text(
                "আবেদন যাচাই সম্পন্ন: {{ application_no }}",
                "Application verified: {{ application_no }}",
                "{{ licence_kind }} · প্রতিষ্ঠান পরিদর্শনের অপেক্ষায়",
                "{{ licence_kind }} · waiting for the site visit",
            ),
            "PUSH": Text(
                "আবেদন যাচাই সম্পন্ন: {{ application_no }}",
                "Application verified: {{ application_no }}",
                "{{ licence_kind }} · প্রতিষ্ঠান পরিদর্শনের অপেক্ষায়",
                "{{ licence_kind }} · waiting for the site visit",
            ),
        },
    ),
    # ---- X7.2: the licence fee (after the CRO's decision) and the licence itself
    "garage.licence_fee_due": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "গ্যারেজ লাইসেন্স ফি পরিশোধের আহ্বান: {{ application_no }}",
                "Garage licence fee due: {{ application_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার গ্যারেজ ও চার্জিং লাইসেন্সের আবেদন {{ application_no }} ({{ licence_kind }}) অনুমোদিত হয়েছে। এর জন্য {{ due_on }} তারিখের মধ্যে {{ fee_amount }} টাকা লাইসেন্স ফি পরিশোধ করতে হবে।",
                "Dear {{ recipient_name }},\n\nYour garage and charging licence application {{ application_no }} ({{ licence_kind }}) has been approved. The licence fee of {{ fee_amount }} is due by {{ due_on }}.",
            ),
            "IN_APP": Text(
                "গ্যারেজ লাইসেন্স ফি দিতে হবে: {{ application_no }}",
                "Garage licence fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
            "PUSH": Text(
                "গ্যারেজ লাইসেন্স ফি দিতে হবে: {{ application_no }}",
                "Garage licence fee due: {{ application_no }}",
                "{{ fee_amount }} টাকা পরিশোধ করুন",
                "Pay {{ fee_amount }}",
            ),
        },
    ),
    "garage.licence_issued": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "গ্যারেজ লাইসেন্স ইস্যু: {{ licence_no }}",
                "Garage licence issued: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার গ্যারেজ ও চার্জিং লাইসেন্স ({{ licence_no }}) ইস্যু হয়েছে। এর মেয়াদ {{ valid_until }}।",
                "Dear {{ recipient_name }},\n\nYour garage and charging licence ({{ licence_no }}) has been issued, valid until {{ valid_until }}.",
            ),
            "IN_APP": Text(
                "গ্যারেজ লাইসেন্স ইস্যু: {{ licence_no }}",
                "Garage licence issued: {{ licence_no }}",
                "মেয়াদ {{ valid_until }}",
                "Valid until {{ valid_until }}",
            ),
            "PUSH": Text(
                "গ্যারেজ লাইসেন্স ইস্যু: {{ licence_no }}",
                "Garage licence issued: {{ licence_no }}",
                "মেয়াদ {{ valid_until }}",
                "Valid until {{ valid_until }}",
            ),
        },
    ),
    # ---- X7.2: the expiry (the owner is told; the garage is hidden and its vehicles flagged)
    "garage.licence_expired": (
        [("APPLICANT", ["SMS", "EMAIL", "IN_APP", "PUSH"])],
        {
            "EMAIL": Text(
                "গ্যারেজ লাইসেন্সের মেয়াদ শেষ: {{ licence_no }}",
                "Garage licence expired: {{ licence_no }}",
                "প্রিয় {{ recipient_name }},\n\nআপনার গ্যারেজ ও চার্জিং লাইসেন্স ({{ licence_no }}) এর মেয়াদ {{ valid_until }} তারিখে শেষ হয়েছে। এই মেয়াদে আবার আবেদন করতে হবে; মেয়াদোত্তীর্ণ লাইসেন্সে নতুন যানবাহন যুক্ত করা যাবে না।",
                "Dear {{ recipient_name }},\n\nYour garage and charging licence ({{ licence_no }}) expired on {{ valid_until }}. You must apply again; no new vehicle may be linked to an expired licence.",
            ),
            "IN_APP": Text(
                "গ্যারেজ লাইসেন্সের মেয়াদ শেষ: {{ licence_no }}",
                "Garage licence expired: {{ licence_no }}",
                "মেয়াদ {{ valid_until }} তারিখে শেষ হয়েছে",
                "Expired on {{ valid_until }}",
            ),
            "PUSH": Text(
                "গ্যারেজ লাইসেন্সের মেয়াদ শেষ: {{ licence_no }}",
                "Garage licence expired: {{ licence_no }}",
                "মেয়াদ {{ valid_until }} তারিখে শেষ হয়েছে",
                "Expired on {{ valid_until }}",
            ),
        },
    ),
    # ---- X8.2: the real SMS gateway refused our messages (the administrators are told; the
    # email to SMS_LOW_CREDIT_ALERT_EMAIL goes out with the event, not through a rule)
    # ---- X13.1: a cloned, fake or tampered chip (the roles of TAG_ALERT_ROLES are told, by default
    # the CRO and the police administrator; an administrator changes who in the setting)
    "tag.clone_suspected": (
        [("TAG_ALERT", ["IN_APP"])],
        {
            "IN_APP": Text(
                "নকল বা ভুয়া চিপের সন্দেহ: {{ tag_uid }}",
                "Cloned or fake chip suspected: {{ tag_uid }}",
                "{{ reason }}; আটকানো: {{ blocked }}",
                "{{ reason }}; blocked: {{ blocked }}",
            ),
        },
    ),
    # ---- X13.3: a plate that is not its registration's own (the CRO and police are told in-app)
    "plate.mismatch": (
        [("TAG_ALERT", ["IN_APP"])],
        {
            "IN_APP": Text(
                "প্লেট নিবন্ধনের সাথে মেলেনি: {{ registration_no }}",
                "Plate does not match the registration: {{ registration_no }}",
                "{{ reason }} ({{ place }})",
                "{{ reason }} ({{ place }})",
            ),
        },
    ),
    # ---- X13.5: a UHF reader flagged something. The officers whose area covers it are told in the
    # app and by e-mail; WATCH_DUTY is the duty officers (setting WATCH_DUTY_ROLES) and is texted
    # only for the reasons in the setting WATCH_SMS_RULES (none by default).
    "watch.hit": (
        [
            ("ZONE_ROLE:police_inspector", ["IN_APP", "EMAIL"]),
            ("ZONE_ROLE:case_officer", ["IN_APP"]),
            ("ROLE:police_admin", ["IN_APP"]),
            ("WATCH_DUTY", ["SMS"]),
        ],
        {
            "IN_APP": Text(
                "রিডার চিহ্নিত করেছে: {{ subject }}",
                "A reader flagged: {{ subject }}",
                "{{ reason }} ({{ proof }}), রিডার {{ reader }}",
                "{{ reason }} ({{ proof }}), reader {{ reader }}",
            ),
            "EMAIL": Text(
                "রিডার চিহ্নিত করেছে: {{ subject }}",
                "A reader flagged: {{ subject }}",
                "{{ reason }} ({{ proof }}), রিডার {{ reader }}। নজরদারির তালিকায় দেখুন: {{ link }}",
                "{{ reason }} ({{ proof }}), reader {{ reader }}. See the watch list: {{ link }}",
            ),
        },
    ),
    "tag.tamper_open": (
        [("TAG_ALERT", ["IN_APP"])],
        {
            "IN_APP": Text(
                "চিপের টেম্পার লুপ খোলা: {{ tag_uid }}",
                "Chip tamper loop open: {{ tag_uid }}",
                "{{ reason }}",
                "{{ reason }}",
            ),
        },
    ),
    "sms.provider_fault": (
        [("PERMISSION:notification.sms_log_view", ["IN_APP"])],
        {
            "IN_APP": Text(
                "এসএমএস প্রদানকারীর ত্রুটি",
                "SMS provider fault",
                "{{ provider }}: {{ response }}",
                "{{ provider }}: {{ response }}",
            ),
        },
    ),
}


# X9.4: the e-mail of an event that changes what the citizen has to do ends with the next step
# (the sentence of ``citizen.next_actions``, the same as on the list, the tracker and the
# dashboard). The text message keeps its 60 characters (``sms_texts``) and does not carry it.
NEXT_STEP_EVENTS = (
    "application.submitted",
    "application.returned",
    "application.clarification_requested",
    "application.approved",
    "form.bought",
    "application.reg_fee_cancelled",
    # the licence applications (driving, garage and charging) and the inspection bookings
    "driving.fee_due",
    "driving.returned",
    "driving.approved",
    "driving.exam_result",
    "driving.licence_fee_due",
    "driving.licence_issued",
    "garage.fee_due",
    "garage.returned",
    "garage.approved",
    "garage.licence_fee_due",
    "garage.licence_issued",
    "booking.confirmed",
    "booking.rescheduled",
    "booking.no_show",
)
for _code in NEXT_STEP_EVENTS:
    _audiences, _texts = DEFAULTS[_code]
    _mail = _texts["EMAIL"]
    _texts["EMAIL"] = Text(
        _mail.subject_bn,
        _mail.subject_en,
        _mail.body_bn + "\n\nপরবর্তী ধাপ: {{ next_step }}",
        _mail.body_en + "\n\nNext step: {{ next_step }}",
    )
