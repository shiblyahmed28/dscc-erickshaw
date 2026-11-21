# ruff: noqa: E501
"""Default notification rules and templates (seeded by ``seed_templates``; an admin edits them in
Settings → Notifications). A new event (for example a P4 payment) is added here and in
``catalogue.py``: no other code changes. Variables must be offered by the event (validated)."""

from typing import NamedTuple


class Text(NamedTuple):
    subject_bn: str
    subject_en: str
    body_bn: str
    body_en: str


# (event code) -> ([(audience, [channels])], {channel: Text})
DEFAULTS: dict[str, tuple[list[tuple[str, list[str]]], dict[str, Text]]] = {
    "application.submitted": (
        [("APPLICANT", ["EMAIL", "IN_APP"]), ("ZONE_ROLE:reviewer", ["IN_APP"])],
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
                "প্রিয় {{ recipient_name }},\n\nআপনার ই-রিক্সার নিবন্ধন সম্পন্ন হয়েছে।\nনিবন্ধন নম্বর: {{ registration_no }}\nনম্বর প্লেট: {{ plate_no }}\nমেয়াদ: {{ valid_until }}\n\nব্লু-বুক ও প্লেট পোর্টাল থেকে ডাউনলোড করতে পারবেন।",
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
        [("TASK_ASSIGNEES", ["EMAIL", "IN_APP"]), ("ZONE_ROLE:approver", ["EMAIL", "IN_APP"])],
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
    "nid_limit.flagged": (
        [("ZONE_ROLE:approver", ["IN_APP"])],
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
                "প্রিয় {{ recipient_name }},\n\nআপনার ই-রিক্সার ফিটনেস পরিদর্শনে ({{ inspection_no }}) ত্রুটি পাওয়া গেছে। ত্রুটি নোটিশ পোর্টালে আছে; মেরামতের পর পুনঃপরিদর্শনের জন্য জানান।",
                "Dear {{ recipient_name }},\n\nDefects were found at the fitness inspection ({{ inspection_no }}) of your e-rickshaw. The defect notice is in the portal; ask for a re-inspection after the repair.",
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
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} নম্বর প্লেটের ই-রিক্সার মালিকানা হস্তান্তর সম্পন্ন হয়েছে। নিবন্ধন নম্বর: {{ registration_no }}।",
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
    "registration.cancelled": (
        [("OWNER", ["EMAIL", "IN_APP"])],
        {
            "EMAIL": Text(
                "নিবন্ধন বাতিল: {{ plate_no }}",
                "Registration cancelled: {{ plate_no }}",
                "প্রিয় {{ recipient_name }},\n\n{{ plate_no }} নম্বর প্লেটের নিবন্ধন ({{ registration_no }}) বাতিল করা হয়েছে।",
                "Dear {{ recipient_name }},\n\nThe registration ({{ registration_no }}) of plate {{ plate_no }} has been cancelled.",
            ),
            "IN_APP": Text(
                "নিবন্ধন বাতিল: {{ plate_no }}",
                "Registration cancelled: {{ plate_no }}",
                "{{ registration_no }}",
                "{{ registration_no }}",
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
}
