import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { LoadingState } from '@/shared/components/LoadingState'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCitizenTracker, type TrackerStep } from '../api/citizenApi'

const MARK: Record<TrackerStep['status'], string> = {
  DONE: '✓',
  SKIPPED: '–',
  ACTIVE: '●',
  PENDING: '○',
  CANCELLED: '×',
}

/** The step tracker (W5.1): every stage with its date, where the application is and what to do
 * next. Officers' names and internal remarks are never part of it. */
export function Tracker({ id }: { id: string }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const q = useCitizenTracker(id)
  if (q.isLoading) return <LoadingState />
  if (!q.data) return null
  const tr = q.data
  const steps = tr.steps.filter((s) => s.status !== 'SKIPPED')
  return (
    <section
      aria-label={t('tracker.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      data-testid="tracker"
    >
      <h2 className="m-0 text-base font-semibold">{t('tracker.title')}</h2>
      <p className="m-0 text-sm" data-testid="tracker-state">
        {t('tracker.state')}: <strong>{lang === 'bn' ? tr.label.bn : tr.label.en}</strong>
      </p>
      <p className="m-0 font-semibold" data-testid="next-action">
        {t('tracker.next')}: {lang === 'bn' ? tr.next_action.bn : tr.next_action.en}
      </p>
      {tr.clock.legal_due_on ? (
        <p className="m-0 text-sm" data-testid="decision-by">
          {t('tracker.decisionBy', {
            date: formatDate(tr.clock.legal_due_on, lang),
            days: formatNumber(tr.clock.sla_days, lang),
          })}
        </p>
      ) : null}
      {steps.length > 0 ? (
        <ol className="m-0 grid list-none gap-2 p-0">
          {steps.map((s) => (
            <li
              key={`${s.step_no}-${s.code}`}
              className={`flex flex-wrap items-center gap-2 text-sm ${s.status === 'ACTIVE' ? 'font-semibold' : ''}`}
              aria-current={s.status === 'ACTIVE' ? 'step' : undefined}
            >
              <span aria-hidden className="w-4 text-center">
                {MARK[s.status]}
              </span>
              <span>{lang === 'bn' ? s.name_bn : s.name_en}</span>
              <span className="text-xs text-muted">{t(`tracker.status.${s.status}`)}</span>
              {s.completed_at ? (
                <time dateTime={s.completed_at} className="text-xs text-muted">
                  {formatDate(s.completed_at, lang)}
                </time>
              ) : null}
              {s.status === 'ACTIVE' && s.invoice_id ? (
                <Link className="text-xs underline" to={`/dues/${s.invoice_id}/pay`}>
                  {t('tracker.pay')}
                </Link>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
      {tr.history.length > 0 ? (
        <details>
          <summary className="cursor-pointer text-sm text-muted">{t('tracker.history')}</summary>
          <ul className="m-0 mt-2 grid list-none gap-1 p-0 text-sm" data-testid="tracker-history">
            {tr.history.map((h) => (
              <li key={`${h.state}-${h.at}`}>
                {lang === 'bn' ? h.label.bn : h.label.en} ·{' '}
                <time dateTime={h.at} className="text-xs text-muted">
                  {formatDate(h.at, lang)}
                </time>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </section>
  )
}
