import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { EMPTY_TASK_FILTERS, useTasks } from '@/features/approvals/api/approvalApi'
import { todayDhaka } from '@/features/settings/lib/dates'
import { EmptyState } from '@/shared/components/EmptyState'
import { formatNumber, pickLang, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

type Tab = 'all' | 'overdue' | 'today'
const TABS: Tab[] = ['all', 'overdue', 'today']

/** "আমার টেবিল" (my desk): my open approval tasks as a register: file number, applicant and zone,
 * service, the step as a stamp and the age (late ones in sindoor). */
export function MyDesk() {
  const { t } = useTranslation('dashboard')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const [tab, setTab] = useState<Tab>('all')
  const today = todayDhaka()
  // the tabs ask the server, so a task beyond the first page still shows under its tab
  const q = useTasks(
    'mine',
    {
      ...EMPTY_TASK_FILTERS,
      sla: tab === 'overdue' ? 'RED' : '',
      due_on: tab === 'today' ? today : '',
    },
    1,
  )
  const rows = q.data?.results ?? []
  // the age counts Dhaka days (created_at is an instant, its UTC date can be the day before)
  const days = (iso: string) =>
    Math.max(
      0,
      Math.round((Date.parse(today) - Date.parse(todayDhaka(new Date(iso)))) / 86_400_000),
    )
  return (
    <section aria-label={t('nothi.desk.title')} data-slot="my-desk" className="grid content-start">
      <div className="flex flex-wrap items-baseline gap-3 border-b border-ink pb-1.5">
        <h3 className="m-0 text-[1.3rem] font-normal" style={{ fontFamily: 'var(--font-head)' }}>
          {t('nothi.desk.title')}
        </h3>
        <div
          role="tablist"
          aria-label={t('nothi.desk.title')}
          className="ms-3 flex gap-3.5 text-sm"
        >
          {TABS.map((id) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={cn(
                'min-h-11 border-0 border-b-2 border-transparent bg-transparent px-0 text-muted',
                tab === id && 'border-accent font-semibold text-ink',
              )}
            >
              {t(`nothi.desk.${id}`)}
            </button>
          ))}
        </div>
        <Link to="/approvals" className="ms-auto min-h-11 py-2 text-sm">
          {t('inbox.all')}
        </Link>
      </div>
      {rows.length === 0 ? (
        <EmptyState title={t('nothi.desk.empty')} />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] border-collapse bg-surface text-[0.92rem]">
            <thead>
              <tr className="bg-soft text-start text-[0.78rem] text-muted">
                {(['file', 'applicant', 'service', 'step', 'age'] as const).map((c) => (
                  <th key={c} scope="col" className="border-b border-line px-2.5 py-2 text-start">
                    {t(`nothi.desk.col.${c}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const age = days(r.created_at)
                const late = r.sla_state === 'RED'
                return (
                  <tr key={r.id} className="border-b border-line align-top hover:bg-soft">
                    <td className="px-2.5 py-2 whitespace-nowrap">
                      <Link
                        to={`/approvals/${r.id}`}
                        className="font-semibold"
                        style={{ fontFamily: 'var(--font-num)' }}
                      >
                        {r.application.application_no}
                      </Link>
                    </td>
                    <td className="px-2.5 py-2">
                      {pickLang(
                        r.application as unknown as Record<string, unknown>,
                        'owner_name',
                        lang,
                      )}
                      {r.application.op_zone_code ? (
                        <small className="block text-[0.78rem] text-muted">
                          {formatZone(r.application.op_zone_code, lang)}
                        </small>
                      ) : null}
                    </td>
                    <td className="px-2.5 py-2">{ta(`type.${r.application.type}`)}</td>
                    <td className="px-2.5 py-2">
                      <span
                        data-slot="stamp"
                        className="inline-block rounded-[2px] border-[1.5px] border-current px-1.5 text-[0.74rem] leading-[1.55] font-semibold whitespace-nowrap text-warn"
                      >
                        {pickLang(r.step as unknown as Record<string, unknown>, 'name', lang)}
                      </span>
                    </td>
                    <td
                      className={cn(
                        'px-2.5 py-2 text-[0.8rem]',
                        late && 'font-semibold text-accent',
                      )}
                      style={{ fontFamily: 'var(--font-num)' }}
                    >
                      {t('nothi.desk.days', { count: age, n: formatNumber(age, lang) })}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
