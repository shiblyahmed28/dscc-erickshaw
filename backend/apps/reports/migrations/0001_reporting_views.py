"""The reporting views (P5.1): ``rpt_vehicle_status`` and the materialised ``rpt_kpi_daily``.

The status view joins pre-aggregated sets (hash joins, unused ones are dropped by the planner) rather
than running a subquery per row: 4x faster at 10,000 vehicles than the first, lateral-join version.
Only the last scan is a lateral lookup (index-driven, evaluated for the rows a page shows).

"Today" inside the views is ``timezone('Asia/Dhaka', now())::date``, the same day the Python
``timezone.localdate()`` gives, so SQL and Python eligibility cannot disagree around midnight UTC.
Rule values (windows, grace) are not in the views: they only expose dates and counts.
"""

from django.db import migrations

NIL = "00000000-0000-0000-0000-000000000000"

OWNERSHIP_VIEW = """
CREATE VIEW rpt_current_ownership AS
SELECT DISTINCT ON (vehicle_id) vehicle_id, person_id FROM fleet_vehicleownership
WHERE period @> (timezone('Asia/Dhaka', now()))::date
ORDER BY vehicle_id, lower(period) DESC
"""

STATUS_VIEW = """
CREATE VIEW rpt_vehicle_status AS
WITH today AS (SELECT (timezone('Asia/Dhaka', now()))::date AS d),
gar AS (
  SELECT DISTINCT ON (vg.vehicle_id) vg.vehicle_id, ga.ward_id FROM fleet_vehiclegarage vg
  JOIN geo_garage ga ON ga.id = vg.garage_id, today
  WHERE vg.is_primary AND vg.period @> today.d ORDER BY vg.vehicle_id
),
fit AS (
  SELECT DISTINCT ON (cert.vehicle_id) cert.vehicle_id, cert.valid_until FROM compliance_fitnesscertificate cert, today
  WHERE cert.status = 'VALID' AND cert.issued_on <= today.d AND cert.valid_until >= today.d
  ORDER BY cert.vehicle_id, cert.valid_until DESC
),
od AS (SELECT registration_id, COUNT(*) AS n FROM compliance_annualcycle WHERE status = 'OVERDUE' GROUP BY registration_id),
ar AS (SELECT registration_id, SUM(total - paid_total) AS owed FROM finance_invoice WHERE status IN ('UNPAID','PARTIAL') AND registration_id IS NOT NULL GROUP BY registration_id),
dr AS (SELECT vehicle_id, COUNT(*) AS n FROM fleet_driverassignment, today WHERE period @> today.d GROUP BY vehicle_id),
oc AS (
  SELECT o.person_id, COUNT(*) AS n FROM fleet_registration r2 JOIN rpt_current_ownership o ON o.vehicle_id = r2.vehicle_id
  WHERE r2.status IN ('ACTIVE','SUSPENDED') GROUP BY o.person_id
)
SELECT r.id AS registration_id, r.vehicle_id, r.registration_no, r.plate_no_bn, r.plate_no_en, r.op_zone_id,
  v.passenger_capacity AS capacity, COALESCE(g.ward_id, p.present_ward_id) AS ward_id, o.person_id AS owner_person_id,
  r.status AS registration_status, r.valid_from, r.valid_until, r.economic_life_end,
  (r.valid_from <= t.d AND t.d <= r.valid_until AND t.d <= r.economic_life_end) AS registration_ok,
  (f.vehicle_id IS NOT NULL) AS fitness_ok, f.valid_until AS fitness_valid_until,
  COALESCE(od.n, 0) AS overdue_cycles, (COALESCE(od.n, 0) = 0) AS dues_ok, COALESCE(ar.owed, 0) AS arrears,
  (r.status = 'ACTIVE' AND r.valid_from <= t.d AND t.d <= r.valid_until AND t.d <= r.economic_life_end
     AND f.vehicle_id IS NOT NULL AND COALESCE(od.n, 0) = 0) AS legally_eligible,
  COALESCE(oc.n, 1) AS owner_vehicle_count, COALESCE(dr.n, 0) AS current_driver_count,
  s.scanned_at AS last_seen_at, s.result AS last_seen_result
FROM fleet_registration r
JOIN fleet_vehicle v ON v.id = r.vehicle_id
CROSS JOIN today t
LEFT JOIN rpt_current_ownership o ON o.vehicle_id = r.vehicle_id
LEFT JOIN person_person p ON p.id = o.person_id
LEFT JOIN gar g ON g.vehicle_id = r.vehicle_id
LEFT JOIN fit f ON f.vehicle_id = r.vehicle_id
LEFT JOIN od ON od.registration_id = r.id
LEFT JOIN ar ON ar.registration_id = r.id
LEFT JOIN dr ON dr.vehicle_id = r.vehicle_id
LEFT JOIN oc ON oc.person_id = o.person_id
LEFT JOIN ops_registration_last_seen s ON s.registration_id = r.id
WHERE r.status IN ('ACTIVE','SUSPENDED')
"""

KPI_VIEW = f"""
CREATE MATERIALIZED VIEW rpt_kpi_daily AS
WITH
apps AS (
  SELECT (timezone('Asia/Dhaka', a.submitted_at))::date AS day,
         COALESCE(a.op_zone_id, '{NIL}'::uuid) AS op_zone_id,
         COUNT(*) AS submitted
  FROM workflow_application a WHERE a.submitted_at IS NOT NULL GROUP BY 1, 2
),
decided AS (
  SELECT (timezone('Asia/Dhaka', a.decided_at))::date AS day,
         COALESCE(a.op_zone_id, '{NIL}'::uuid) AS op_zone_id,
         COUNT(*) FILTER (WHERE a.state IN ('APPROVED', 'ISSUED')) AS approved,
         COUNT(*) FILTER (WHERE a.state IN ('REJECTED', 'APPEALED')) AS rejected
  FROM workflow_application a WHERE a.decided_at IS NOT NULL GROUP BY 1, 2
),
breaches AS (
  SELECT a.sla_due_on AS day, COALESCE(a.op_zone_id, '{NIL}'::uuid) AS op_zone_id, COUNT(*) AS n
  FROM workflow_application a
  WHERE a.sla_due_on IS NOT NULL
    AND (a.decided_at IS NULL OR (timezone('Asia/Dhaka', a.decided_at))::date > a.sla_due_on)
    AND a.state NOT IN ('DRAFT', 'AWAITING_PAYMENT', 'WITHDRAWN')
  GROUP BY 1, 2
),
paid AS (
  SELECT (timezone('Asia/Dhaka', i.paid_at))::date AS day,
         COALESCE(rg.op_zone_id, ap.op_zone_id, '{NIL}'::uuid) AS op_zone_id,
         i.paid_channel AS channel, SUM(i.paid_total) AS amount
  FROM finance_invoice i
  LEFT JOIN fleet_registration rg ON rg.id = i.registration_id
  LEFT JOIN workflow_application ap ON ap.id = i.application_id
  WHERE i.paid_at IS NOT NULL AND i.status IN ('PAID', 'PARTIAL')
  GROUP BY 1, 2, 3
),
revenue AS (
  SELECT day, op_zone_id, SUM(amount) AS total,
         jsonb_object_agg(COALESCE(NULLIF(channel, ''), 'UNKNOWN'), amount) AS by_channel
  FROM paid GROUP BY 1, 2
),
fees AS (
  SELECT day, op_zone_id, jsonb_object_agg(code, amount) AS by_fee FROM (
    SELECT (timezone('Asia/Dhaka', i.paid_at))::date AS day,
           COALESCE(rg.op_zone_id, ap.op_zone_id, '{NIL}'::uuid) AS op_zone_id,
           l.code, SUM(l.line_total) AS amount
    FROM finance_invoice i
    JOIN finance_invoice_line l ON l.invoice_id = i.id
    LEFT JOIN fleet_registration rg ON rg.id = i.registration_id
    LEFT JOIN workflow_application ap ON ap.id = i.application_id
    WHERE i.paid_at IS NOT NULL AND i.status = 'PAID'
    GROUP BY 1, 2, 3
  ) x GROUP BY 1, 2
),
scans AS (
  SELECT (timezone('Asia/Dhaka', sc.scanned_at))::date AS day,
         COALESCE(rg.op_zone_id, sc.op_zone_at_location_id, '{NIL}'::uuid) AS op_zone_id,
         COUNT(*) AS n,
         COUNT(*) FILTER (WHERE sc.result = 'OUT_OF_ZONE' OR sc.on_restricted_road) AS out_of_zone
  FROM ops_field_scan sc LEFT JOIN fleet_registration rg ON rg.id = sc.registration_id
  GROUP BY 1, 2
),
keys AS (
  SELECT day, op_zone_id FROM apps UNION SELECT day, op_zone_id FROM decided
  UNION SELECT day, op_zone_id FROM breaches UNION SELECT day, op_zone_id FROM revenue
  UNION SELECT day, op_zone_id FROM scans
)
SELECT
  (k.day::text || ':' || k.op_zone_id::text) AS key,
  k.day, k.op_zone_id,
  COALESCE(apps.submitted, 0)::int AS apps_submitted,
  COALESCE(decided.approved, 0)::int AS apps_approved,
  COALESCE(decided.rejected, 0)::int AS apps_rejected,
  COALESCE(breaches.n, 0)::int AS sla_breaches,
  COALESCE(revenue.total, 0)::numeric(14, 2) AS revenue_total,
  COALESCE(revenue.by_channel, '{{}}'::jsonb) AS revenue_by_channel,
  COALESCE(fees.by_fee, '{{}}'::jsonb) AS revenue_by_fee,
  COALESCE(scans.n, 0)::int AS scans,
  COALESCE(scans.out_of_zone, 0)::int AS out_of_zone_scans
FROM keys k
LEFT JOIN apps ON apps.day = k.day AND apps.op_zone_id = k.op_zone_id
LEFT JOIN decided ON decided.day = k.day AND decided.op_zone_id = k.op_zone_id
LEFT JOIN breaches ON breaches.day = k.day AND breaches.op_zone_id = k.op_zone_id
LEFT JOIN revenue ON revenue.day = k.day AND revenue.op_zone_id = k.op_zone_id
LEFT JOIN fees ON fees.day = k.day AND fees.op_zone_id = k.op_zone_id
LEFT JOIN scans ON scans.day = k.day AND scans.op_zone_id = k.op_zone_id
"""


class Migration(migrations.Migration):
    dependencies = [
        ("ops", "0002_registration_last_seen"),
        ("fleet", "0004_registration_models"),
        ("compliance", "0004_invoice_links"),
        ("finance", "0004_backfill_application_invoices"),
        ("workflow", "0005_appeals"),
        ("person", "0003_nid_optional"),
        ("geo", "0002_garage_charging_parking"),
    ]
    operations = [
        migrations.RunSQL(OWNERSHIP_VIEW, reverse_sql="DROP VIEW IF EXISTS rpt_current_ownership"),
        migrations.RunSQL(STATUS_VIEW, reverse_sql="DROP VIEW IF EXISTS rpt_vehicle_status"),
        migrations.RunSQL(
            KPI_VIEW,
            reverse_sql="DROP MATERIALIZED VIEW IF EXISTS rpt_kpi_daily",
        ),
        migrations.RunSQL(
            "CREATE UNIQUE INDEX rpt_kpi_daily_key ON rpt_kpi_daily (key)",
            reverse_sql="DROP INDEX IF EXISTS rpt_kpi_daily_key",
        ),
        migrations.RunSQL(
            "CREATE INDEX rpt_kpi_daily_day ON rpt_kpi_daily (day, op_zone_id)",
            reverse_sql="DROP INDEX IF EXISTS rpt_kpi_daily_day",
        ),
    ]
