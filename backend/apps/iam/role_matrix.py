"""X10.1 (ADR-X82): the tested role matrix. For each default role, a sample of the pages and
actions it must hold and must not hold. ``iam/tests/test_x101_rbac.py`` checks every line against
the seeded role and the API; ``make docs-gen`` writes it into docs/RBAC.md §10 (section
``role_matrix``), so the document and the test cannot differ. Change a role here and in the
registry together."""

from typing import NamedTuple


class MatrixRow(NamedTuple):
    role: str
    pages_allowed: tuple[str, ...]
    pages_refused: tuple[str, ...]
    actions_allowed: tuple[str, ...]
    actions_refused: tuple[str, ...]


MATRIX: tuple[MatrixRow, ...] = (
    MatrixRow(
        "super_admin",
        (
            "page.dashboard",
            "page.users",
            "page.roles",
            "page.settings",
            "page.police_dashboard",
            "page.manufacturer",
        ),
        (),
        ("role.manage", "settings.system", "citizen_account.set_password"),
        (),
    ),
    MatrixRow(
        "dscc_admin",
        (
            "page.dashboard",
            "page.users",
            "page.roles",
            "page.audit",
            "page.settings",
            "page.revenue",
            "page.applications",
        ),
        (),
        ("user.manage", "role.manage", "audit.view", "approval.act"),
        ("settings.system", "settings.police.fitness", "citizen_account.set_password"),
    ),
    MatrixRow(
        "data_entry_operator",
        ("page.dashboard", "page.applications", "page.owners", "page.revenue"),
        (
            "page.users",
            "page.roles",
            "page.audit",
            "page.approvals",
            "page.police_dashboard",
            "page.manufacturer",
        ),
        ("application.create_counter", "person.create", "payment.record_counter"),
        ("approval.act", "invoice.cancel", "role.manage"),
    ),
    MatrixRow(
        "officer",
        (
            "page.dashboard",
            "page.applications",
            "page.approvals",
            "page.owners",
            "page.garages",
            "page.chassis_review",
        ),
        ("page.users", "page.roles", "page.audit", "page.police_dashboard", "page.manufacturer"),
        (
            "application.verify_documents",
            "application.return",
            "application.request_clarification",
            "person.nid_verify",
            "registration.issue_documents",
        ),
        ("registration.approve_final", "invoice.cancel", "role.manage", "fitness.countersign"),
    ),
    MatrixRow(
        "police_inspector",
        ("page.fitness", "page.police_bookings", "page.police_dashboard"),
        ("page.users", "page.applications", "page.revenue", "page.manufacturer"),
        ("inspection.record", "scan.perform", "violation.record", "case.view"),
        ("fitness.countersign", "approval.escalate", "case.manage"),
    ),
    MatrixRow(
        "police_countersigner",
        ("page.fitness", "page.police_dashboard"),
        ("page.users", "page.applications", "page.manufacturer"),
        ("fitness.countersign",),
        ("inspection.record",),
    ),
    MatrixRow(
        "cro",
        ("page.applications", "page.approvals", "page.enforcement"),
        ("page.users", "page.roles", "page.police_dashboard", "page.manufacturer"),
        (
            "registration.approve_final",
            "registration.reject",
            "approval.escalate",
            "registration.suspend",
            "appeal.decide",
        ),
        ("invoice.cancel", "role.manage"),
    ),
    MatrixRow(
        "finance_officer",
        ("page.revenue", "page.reports"),
        (
            "page.users",
            "page.applications",
            "page.approvals",
            "page.police_dashboard",
            "page.manufacturer",
        ),
        (
            "invoice.create",
            "invoice.cancel",
            "cycle.waive",
            "report.revenue",
            "finance.refund_decide",
        ),
        ("approval.act", "registration.approve_final"),
    ),
    MatrixRow(
        "case_officer",
        ("page.enforcement", "page.vehicles"),
        ("page.users", "page.applications", "page.revenue", "page.manufacturer"),
        ("case.manage", "violation.record"),
        ("approval.act", "invoice.create"),
    ),
    MatrixRow(
        "auditor",
        ("page.dashboard", "page.audit", "page.users", "page.revenue", "page.police_dashboard"),
        (),
        ("audit.view",),
        ("user.manage", "role.manage", "approval.act", "invoice.create", "payment.record_counter"),
    ),
    MatrixRow(
        "dl_examiner",
        ("page.appointments", "page.checklists", "page.licences"),
        ("page.users", "page.revenue", "page.police_dashboard", "page.manufacturer"),
        ("appointment.schedule", "checklist.fill", "approval.act"),
        ("application.verify_documents", "invoice.create"),
    ),
    MatrixRow(
        "committee_member",
        ("page.committee",),
        ("page.dashboard", "page.applications", "page.users"),
        ("committee.vote",),
        ("committee.decide", "approval.act"),
    ),
)
