# ruff: noqa: E501
"""The short English text of every event message (X8.2).

Every event that sends an e-mail sends a text message too, so a citizen who does not read e-mail
still hears what happened. The text lives in the ``Template`` row (like every other message), so
an administrator can edit it in Settings → Notifications; the seed never overwrites an edited row.

**The text is short.** It must fit in ``SMS_MAX_CHARS`` (60 by default) *including* the ``DSCC:``
prefix, because that is what the gateway charges for. The English text is used for both languages:
a Bangla SMS needs Unicode, which the gateway does not support yet, and it costs more.

Two rules the texts follow:

* **A number is never cut.** The cut happens at a word boundary and keeps every run of digits whole
  (see ``integrations.sms.text``), so an application number or an amount is never broken.
* **No link in a text.** The citizen opens the portal to see the details; a link would be cut and
  would stop working.

One value is not known in advance: the **reason** an officer wrote when an application was sent
back. It is free text and can be longer than a text message. When the message does not fit, the
reason is shortened to the room that is left (cut at a word boundary, never inside a number) and
the whole reason stays in the e-mail, in the app and in the portal.
"""

#: The English text of every event that also sends an e-mail. The key is the event code.
#: The Bangla text is the same: the gateway carries ASCII only for now (X8.2).
SMS_TEXTS: dict[str, str] = {
    # ---- the application and the form
    "application.submitted": "App {{ application_no }} received.",
    "form.bought": "Form bought. App {{ application_no }}.",
    "form.expired": "Form {{ application_no }} expired. Buy a new one.",
    "application.returned": "App {{ application_no }} returned for correction.",
    "application.clarification_requested": "App {{ application_no }}: a question for you.",
    "application.approved": "App {{ application_no }} approved.",
    "application.rejected": "App {{ application_no }} rejected: appeal by {{ appeal_deadline }}.",
    # ---- the inspection
    "booking.confirmed": "Inspection {{ scheduled_on }} {{ start_time }} confirmed.",
    "booking.rescheduled": "Inspection moved to {{ scheduled_on }} {{ start_time }}.",
    "booking.no_show": "Inspection missed. Book a new time in the portal.",
    "booking.reminder_day": "Inspection tomorrow at {{ start_time }}.",
    "booking.reminder_soon": "Inspection today at {{ start_time }}.",
    # ---- X9.3: an officer changed a citizen account
    "citizen_account.contact_changed": "Your login details were changed.",
    "citizen_account.password_reset_by_officer": "A password reset link was sent to you.",
    "citizen_account.locked": "Your account was locked. Call the office.",
    "citizen_account.unlocked": "Your account is open again.",
    "citizen_account.password_set_by_officer": "Your password was changed. Not you? Call us.",
    "citizen_account.signed_out_by_officer": "The office signed you out of all devices.",
    # ---- the appointments
    "appointment.scheduled": "{{ purpose }} on {{ scheduled_on }} at {{ start_time }}.",
    "appointment.changed": "{{ purpose }} moved to {{ scheduled_on }} at {{ start_time }}.",
    "appointment.cancelled": "Cancelled: {{ purpose }} on {{ scheduled_on }}.",
    # ---- the fee
    "application.reg_fee_due_soon": "Pay the reg. fee {{ amount }} by {{ due_on }}.",
    "application.reg_fee_reversed": "Reg. fee reversed for {{ application_no }}. Pay again.",
    "application.reg_fee_cancelled": "App {{ application_no }} cancelled: reg. fee not paid.",
    "renewal.due": "Renew {{ plate_no }} by {{ due_on }}.",
    "renewal.overdue": "{{ plate_no }}: renewal overdue, {{ amount }}.",
    # ---- the registration
    "registration.issued": "Registration done. Plate {{ plate_no }}.",
    "registration.service_done": "Service of {{ application_no }} is complete.",
    "registration.handed_over": "Documents of {{ application_no }} received.",
    "registration.transferred": "Ownership of {{ plate_no }} transferred.",
    "registration.life_ending": "Reg. {{ plate_no }} ends {{ life_end }}.",
    "registration.cancelled": "Registration of {{ plate_no }} cancelled.",
    "registration.suspended": "Registration of {{ plate_no }} suspended.",
    "registration.reinstated": "{{ plate_no }} registration active again.",
    # ---- the money
    "invoice.created": "Invoice {{ invoice_no }}: {{ total }} due {{ due_date }}.",
    "payment.received": "Paid {{ amount }}. Receipt {{ receipt_no }}.",
    "payment.failed": "Payment of {{ amount }} failed. Try again in the portal.",
    "payment.reversed": "Payment of {{ amount }} reversed. Invoice due again.",
    "payment.mismatch": "Payment {{ payment_no }} does not match. Please check.",
    # ---- the fitness
    "fitness.failed": "Fitness failed. Defects in the portal.",
    "fitness.expired": "Fitness certificate {{ cert_no }} expired.",
    "fitness.renewal_due": "Fitness certificate {{ cert_no }} ends {{ valid_until }}.",
    # ---- the work of the officers
    "application.decision_warning": "Decide {{ application_no }} by {{ due_on }}.",
    "application.decision_overdue": "Decision of {{ application_no }} was due {{ due_on }}.",
    "task.escalated": "Task of {{ application_no }} escalated to you.",
    "task.sla_breached": "Deadline of {{ application_no }} passed.",
    "appeal.decided": "Appeal {{ appeal_no }}: {{ decision }}.",
    "committee.round_opened": "App {{ application_no }} awaits your vote.",
    "committee.decided": "App {{ application_no }}: committee {{ decision }} it.",
    # ---- the licences
    "licence.expiring": "Licence {{ licence_no }} ends {{ valid_until }}.",
    "licence.expired": "Licence {{ licence_no }} expired on {{ valid_until }}.",
    "licence.suspended": "Licence {{ licence_no }} is suspended.",
    "licence.reinstated": "Licence {{ licence_no }} is active again.",
    "licence.cancelled": "Licence {{ licence_no }} is cancelled.",
    # ---- the manufacturer and the chassis
    "manufacturer.decided": "App {{ application_no }}: committee {{ decision }} it.",
    "manufacturer.fee_due": "App {{ application_no }} approved. Fee {{ amount }} due.",
    "manufacturer.licence_issued": "Manufacturer licence {{ licence_no }} issued.",
    "manufacturer.licence_expiring": "Licence {{ licence_no }} ends {{ valid_to }}.",
    "manufacturer.licence_expired": "Licence {{ licence_no }} expired on {{ valid_to }}.",
    "manufacturer.awaiting_issue": "Licence fee of {{ application_no }} paid. Issue it.",
    "manufacturer.model_decided": "Model {{ model_name }}: committee {{ decision }} it.",
    "manufacturer.model_licensed": "Model {{ model_name }} approved: {{ quota }} vehicles.",
    "chassis.batch_submitted": "Batch {{ batch_no }}: {{ count }} chassis sent.",
    "chassis.batch_verified": "Batch {{ batch_no }}: {{ count }} chassis await approval.",
    "chassis.batch_reviewed": "Batch {{ batch_no }}: {{ decision }}.",
    "chassis.suspicious_attempt": "Chassis {{ chassis_no }} frozen. Please check.",
    "chassis.duplicate_found": "Chassis {{ chassis_no }} is a duplicate. Please check.",
    "chassis.mismatch": "Chassis {{ chassis_no }} parts do not match.",
    "chassis.protection_changed": "Chassis protection settings changed. Please check.",
    "chassis.chip_mismatch": "Chassis {{ chassis_no }}: chip did not match. Check it.",
    "watch.hit": "Flag: {{ subject }}: {{ reason }}",
    # ---- the enforcement
    "enforcement.case_filed": "Case {{ case_no }} filed. Fine {{ fine_amount }}.",
    "enforcement.case_settled": "Case {{ case_no }} settled.",
    "enforcement.case_reopened": "Case {{ case_no }} is open again.",
    "enforcement.case_forwarded": "Case {{ case_no }} sent to court.",
    "enforcement.case_withdrawn": "Case {{ case_no }} withdrawn.",
    "accident.recorded": "Accident {{ accident_no }} recorded.",
    "fine.due_reminder": "Case {{ case_no }}: fine {{ fine_amount }} due {{ due_date }}.",
    # ---- the driving licence (the learner permit)
    "driving.fee_due": "App {{ application_no }}: pay {{ fee_amount }} by {{ due_on }}.",
    "driving.returned": "{{ application_no }} back: {{ reason }}",
    "driving.approved": "Permit {{ licence_no }} issued for learning only.",
    "driving.exam_result": "{{ application_no }} exam {{ exam_outcome }}{% if next_attempt_on %}, next {{ next_attempt_on }}{% endif %}.",
    "driving.licence_fee_due": "App {{ application_no }}: pay {{ fee_amount }} by {{ due_on }}.",
    "driving.licence_issued": "Licence {{ licence_no }} issued.",
    # ---- the garage and charging point licence
    "garage.fee_due": "App {{ application_no }} ({{ licence_kind }}): pay {{ fee_amount }}.",
    "garage.returned": "{{ application_no }} back: {{ reason }}",
    "garage.approved": "App {{ application_no }} ({{ licence_kind }}) verified.",
    "garage.licence_fee_due": "App {{ application_no }} ({{ licence_kind }}): pay {{ fee_amount }}.",
    "garage.licence_issued": "{{ licence_no }} issued, valid till {{ valid_until }}.",
    "garage.licence_expired": "Licence {{ licence_no }} expired on {{ valid_until }}.",
    # ---- the reports and the failures
    "export.ready": "The {{ definition_name }} export is ready.",
    "issuance.failed": "Issuance of {{ application_no }} failed.",
    "issuance.documents_failed": "Documents of {{ registration_no }} not made.",
    "rejection.letter_failed": "Rejection letter of {{ application_no }} not made.",
    "appeal.letter_failed": "Appeal letter {{ appeal_no }} not made.",
    "application.form_number_failed": "App number not issued. Ask support.",
    "application.stage_resume_failed": "A fee change of {{ application_no }} failed.",
    "application.fitness_failed": "App {{ application_no }} failed the fitness test.",
}


def sms_text(event_code: str) -> str | None:
    """The English text of the message of one event, or ``None`` when it has none.

    The subject of an SMS is the same short phrase as the body, so the row reads well in the
    template editor; the gateway is sent the body only.
    """
    return SMS_TEXTS.get(event_code)
