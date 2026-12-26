import { useTranslation } from 'react-i18next'
import { RecordLink } from '@/shared/auth/RecordLink'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatDate, formatDateTime, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { DrilldownKpi, DrillRow } from '../types'

import { familyOf } from '../lib/family'

const s = (v: DrillRow[string]) => (v === null || v === undefined ? '' : String(v))

/** The rows behind a KPI, with the columns of their family. Colour is never the only signal. */
export function DrilldownTable({ kpi, rows }: { kpi: DrilldownKpi; rows: DrillRow[] }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const family = familyOf(kpi)
  const name = (r: DrillRow, prefix: string) =>
    lang === 'bn' ? s(r[`${prefix}_bn`]) : s(r[`${prefix}_en`]) || s(r[`${prefix}_bn`])
  const head = (cols: string[]) => (
    <tr>
      {cols.map((c) => (
        <th key={c} scope="col" className="px-2 py-1.5 text-start text-xs font-semibold text-muted">
          {t(`col.${c}`)}
        </th>
      ))}
    </tr>
  )
  const cell = 'border-t border-line px-2 py-2 align-top text-sm'
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse" aria-label={t(`kpi.${kpi}`)}>
        <thead>
          {family === 'vehicle'
            ? head(['plate', 'zone', 'owner', 'status', 'arrears'])
            : family === 'application'
              ? head(['application', 'applicant', 'zone', 'due'])
              : family === 'scan'
                ? head(['when', 'vehicle', 'result'])
                : family === 'invoice'
                  ? head(['invoice', 'kind', 'amount', 'when'])
                  : head(['owner', 'vehicles'])}
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr
              key={
                s(r.registration_id) ||
                s(r.application_id) ||
                s(r.invoice_id) ||
                s(r.scan_id) ||
                s(r.person_id) ||
                i
              }
            >
              {family === 'vehicle' ? (
                <>
                  <td className={cell}>
                    <RecordLink to={`/vehicles/${s(r.vehicle_id)}`} className="font-semibold">
                      {lang === 'bn' ? s(r.plate_no_bn) : s(r.plate_no_en)}
                    </RecordLink>
                  </td>
                  <td className={cell}>{s(r.zone)}</td>
                  <td className={cell}>{name(r, 'owner_name')}</td>
                  <td className={cell}>
                    <StatusChip variant={r.legally_eligible ? 'good' : 'warning'}>
                      {t(r.legally_eligible ? 'status.eligible' : 'status.notEligible')}
                    </StatusChip>
                  </td>
                  <td className={cell}>
                    {Number(r.arrears) > 0 ? formatMoney(s(r.arrears), lang) : '—'}
                  </td>
                </>
              ) : family === 'application' ? (
                <>
                  <td className={cell}>
                    <RecordLink
                      to={`/applications/${s(r.application_id)}`}
                      className="font-semibold"
                    >
                      {s(r.application_no)}
                    </RecordLink>
                  </td>
                  <td className={cell}>{name(r, 'applicant_name')}</td>
                  <td className={cell}>{s(r.zone)}</td>
                  <td className={cell}>{r.sla_due_on ? formatDate(s(r.sla_due_on), lang) : '—'}</td>
                </>
              ) : family === 'scan' ? (
                <>
                  <td className={cell}>{formatDateTime(s(r.scanned_at), lang)}</td>
                  <td className={cell}>{s(r.registration_no) || '—'}</td>
                  <td className={cell}>
                    <StatusChip variant="critical">
                      {t(
                        r.on_restricted_road ? 'scan.restricted' : `scan.${s(r.result)}`,
                        s(r.result),
                      )}
                    </StatusChip>
                  </td>
                </>
              ) : family === 'invoice' ? (
                <>
                  <td className={cell}>{s(r.invoice_no)}</td>
                  <td className={cell}>{s(r.kind)}</td>
                  <td className={cell}>{formatMoney(s(r.paid_total), lang)}</td>
                  <td className={cell}>{formatDateTime(s(r.paid_at), lang)}</td>
                </>
              ) : (
                <>
                  <td className={cell}>
                    <RecordLink to={`/owners/${s(r.person_id)}`} className="font-semibold">
                      {name(r, 'name')}
                    </RecordLink>
                  </td>
                  <td className={cell}>{formatNumber(Number(r.vehicles), lang)}</td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
