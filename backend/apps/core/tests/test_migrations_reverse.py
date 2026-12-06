"""Phase W1 audit: the migrations of W1.1 and W1.2 run backwards and forwards again (AGENTS.md §4).

Runs inside the test's own transaction (PostgreSQL has transactional DDL), so everything is rolled
back afterwards. ``transaction=True`` must not be used here: it flushes the data the migrations
seed (organisations, roles) and breaks every test after it."""

import pytest
from django.core.management import call_command
from django.db import connection

pytestmark = pytest.mark.django_db


def _migrate(app: str, name: str) -> None:
    # A real ``migrate`` commits each migration, so deferred foreign-key checks run between them.
    # Here they share the test's transaction: without this, a data migration that deletes rows
    # leaves pending trigger events and the next DROP TABLE fails (enforcement 0002, FX1-2).
    with connection.cursor() as cur:
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
    call_command("migrate", app, name, verbosity=0)


def _latest(app: str) -> str:
    from django.db.migrations.loader import MigrationLoader

    loader = MigrationLoader(connection)
    return max(n for a, n in loader.disk_migrations if a == app)


@pytest.mark.parametrize(
    ("app", "back_to"),
    [
        ("core", "0010"),  # W1.2 versioned settings (columns, exclusion constraint)
        ("iam", "0010"),  # W2.1 one-time codes and citizen phone uniqueness
        ("notify", "0002"),  # W2.2 event catalogue, devices, SMS outbox, PUSH
        ("fleet", "0012"),  # W4.1 manufacturer submission
        ("fleet", "0013"),  # W4.2 chassis review stamps
        ("fleet", "0014"),  # audit: manufacturer roles lose document.view
        ("finance", "0012"),  # W3.2 refunds, reconciliation, counter day
        ("finance", "0009"),  # W3.1 payees, channels, payee on fees, invoices and Mushaks
        (
            "workflow",
            "0007",
        ),  # W5.1 to W7.1: stages, status history, checks, forms, booking, renewal
        ("workflow", "0013"),  # W6.1 booking link, W6.3 renewal type, W7.1 reminder date
        ("reports", "0002"),  # W5.1 KPI view for the new statuses
        ("police", "0001"),  # W6.3 place coordinates
        ("compliance", "0004"),  # W6.2 inspection ticks and notes
        ("fleet", "0015"),  # W7.2 document handover
        ("iam", "0011"),  # W7.2 the HANDOVER code purpose
        ("fleet", "0021"),  # X5.3 the manufacturer expiry suspension
        ("fleet", "0022"),  # X5.3 retiring the interim model review
        ("fleet", "0023"),  # X5.4 the chassis protection fields
        ("iam", "0020"),  # X5.3 model.review leaves the registry
        # X6.3 the legacy driver card mapping and XR-2 its validity fix (back to 0007: "0008" was
        # the latest migration, so that case reversed nothing)
        ("licensing", "0007"),
        ("core", "0017"),  # X6.2 the driving exam pass mark moves to the driving group
        ("core", "0018"),  # X9.1 H.4 (4) the chassis limits and the refund switches move group
        ("geo", "0007"),  # X7.1 the charging point's owner
        ("reports", "0005"),  # X8.1 the fixed report's export key and filters
    ],
)
def test_the_migration_runs_backwards_and_forwards(app, back_to):
    latest = _latest(app)
    try:
        _migrate(app, back_to)
        _migrate(app, latest)
    finally:
        _migrate(app, latest)
    with connection.cursor() as cur:
        cur.execute("select count(*) from django_migrations where app = %s", [app])
        assert cur.fetchone()[0] > 0


def test_the_organisation_migrations_of_w11_reverse_too():
    latest = _latest("iam")
    try:
        _migrate("iam", "0007")
        _migrate("iam", latest)
    finally:
        _migrate("iam", latest)
