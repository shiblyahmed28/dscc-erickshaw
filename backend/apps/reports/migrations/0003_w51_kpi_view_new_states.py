"""W5.1: the daily KPI view counts approvals and deadline breaches with the new statuses
(REGISTERED / READY_FOR_COLLECTION / COLLECTED; no AWAITING_PAYMENT any more). workflow 0008
dropped the old view because the status column changed."""

from django.db import migrations

NIL = "00000000-0000-0000-0000-000000000000"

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
         COUNT(*) FILTER (WHERE a.state IN ('REGISTERED', 'READY_FOR_COLLECTION', 'COLLECTED')) AS approved,
         COUNT(*) FILTER (WHERE a.state IN ('REJECTED', 'APPEALED')) AS rejected
  FROM workflow_application a WHERE a.decided_at IS NOT NULL GROUP BY 1, 2
),
breaches AS (
  SELECT a.sla_due_on AS day, COALESCE(a.op_zone_id, '{NIL}'::uuid) AS op_zone_id, COUNT(*) AS n
  FROM workflow_application a
  WHERE a.sla_due_on IS NOT NULL
    AND (a.decided_at IS NULL OR (timezone('Asia/Dhaka', a.decided_at))::date > a.sla_due_on)
    AND a.state NOT IN ('DRAFT', 'WITHDRAWN', 'CANCELLED')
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
    dependencies = [("reports", "0002_state_models"), ("workflow", "0009_w51_map_old_states")]

    operations = [
        migrations.RunSQL(
            KPI_VIEW
            + ";CREATE UNIQUE INDEX rpt_kpi_daily_key ON rpt_kpi_daily (key);"
            + "CREATE INDEX rpt_kpi_daily_day ON rpt_kpi_daily (day, op_zone_id)",
            reverse_sql="DROP MATERIALIZED VIEW IF EXISTS rpt_kpi_daily",
        )
    ]
