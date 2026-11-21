import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useTasks } from '@/features/approvals/api/approvalApi'
import { SlaChip } from '@/features/approvals/components/SlaChip'
import { EmptyState } from '@/shared/components/EmptyState'
import { useLang } from '@/shared/i18n/useLang'

/** "Waiting for my approval": my five oldest open tasks with their SLA chips. */
export function InboxWidget() {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const q = useTasks('mine', { sla: '', type: '', q: '' }, 1)
  const rows = (q.data?.results ?? []).slice(0, 5)
  return (
    <section
      aria-label={t('inbox.title')}
      className="grid content-start gap-2 rounded-xl border border-line bg-surface p-4"
    >
      <div className="flex items-center justify-between">
        <h3 className="m-0 text-sm font-semibold">{t('inbox.title')}</h3>
        <Link to="/approvals" className="min-h-11 py-2 text-xs">
          {t('inbox.all')}
        </Link>
      </div>
      {rows.length === 0 ? (
        <EmptyState title={t('inbox.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {rows.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center gap-2 text-sm">
              <Link to={`/approvals/${r.id}`} className="min-h-11 py-2 font-semibold">
                {r.application.application_no}
              </Link>
              <span className="text-muted">
                {lang === 'bn'
                  ? r.application.owner_name_bn
                  : r.application.owner_name_en || r.application.owner_name_bn}
              </span>
              <span className="ms-auto">
                <SlaChip state={r.sla_state} dueOn={r.due_on} paused={r.paused} />
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
