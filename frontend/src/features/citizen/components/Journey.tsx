import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import type { TrackerStep } from '../api/citizenApi'

/** The journey of an application (X12.6): the stages the tracker already lists, drawn as a line.
 * Poth: a vertical line with stations (done charcoal, current yellow, to come hollow). Nothi: a
 * ruled route with stops. The data is the tracker's own (`TrackerStep`); nothing is decided here,
 * and the markup keeps the tracker's hooks (`data-progress`, `aria-current`). */
export function Journey({ steps, variant }: { steps: TrackerStep[]; variant: 'poth' | 'nothi' }) {
  const { t } = useTranslation('citizen')
  const lang = useLang()
  const shown = steps.filter((s) => s.progress !== 'SKIPPED')
  return (
    <ol
      data-testid="tracker-steps"
      data-slot="journey"
      data-variant={variant}
      className="m-0 list-none p-0"
    >
      {shown.map((s) => (
        <li
          key={`${s.step_no}-${s.code}`}
          data-progress={s.progress}
          data-slot="journey-stop"
          aria-current={s.progress === 'CURRENT' ? 'step' : undefined}
          className={cn(
            'relative flex min-h-11 flex-wrap items-center gap-x-3 gap-y-0.5 ps-9 text-sm',
            s.progress === 'CURRENT' || s.progress === 'FAILED' ? 'font-semibold' : '',
          )}
        >
          <span aria-hidden data-slot="journey-dot" />
          <span>{lang === 'bn' ? s.name_bn : s.name_en}</span>
          <span className="text-xs text-muted">{t(`tracker.progress.${s.progress}`)}</span>
          {s.completed_at ? (
            <time dateTime={s.completed_at} className="text-xs text-muted">
              {formatDate(s.completed_at, lang)}
            </time>
          ) : null}
          {s.progress === 'CURRENT' && s.invoice_id ? (
            <Link
              className="min-h-11 content-center text-xs underline"
              to={`/dues/${s.invoice_id}/pay`}
            >
              {t('tracker.pay')}
            </Link>
          ) : null}
        </li>
      ))}
    </ol>
  )
}
