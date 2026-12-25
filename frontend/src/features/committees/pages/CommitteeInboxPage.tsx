import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRounds } from '../api/committeeApi'

const STATUSES = ['OPEN', 'DECIDED', 'CLOSED', 'CANCELLED']

/** The rounds of my committees: what waits for a vote, and what was decided (X3.4). */
export default function CommitteeInboxPage() {
  const { t } = useTranslation('committees')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const [status, setStatus] = useState('OPEN')
  const q = useRounds({ status })

  return (
    <div className="grid gap-4">
      <PageHeader title={t('inbox.title')} />
      <Field label={t('inbox.show')} className="max-w-xs">
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {t(`status.${s}`)}
              </option>
            ))}
            <option value="">{t('inbox.all')}</option>
          </select>
        )}
      </Field>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (q.data ?? []).length === 0 ? (
        <EmptyState title={t('inbox.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {(q.data ?? []).map((r) => (
            <li
              key={r.id}
              className="relative hover:bg-soft grid gap-1 rounded-xl border border-line bg-surface p-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Link
                  to={`/committee/rounds/${r.id}`}
                  className="inline-block min-h-11 content-center font-semibold underline after:absolute after:inset-0 after:rounded-xl"
                >
                  {r.application.application_no} ·{' '}
                  {lang === 'bn'
                    ? r.application.applicant_bn
                    : r.application.applicant_en || r.application.applicant_bn}
                </Link>
                <StatusChip variant={r.status === 'OPEN' ? 'warning' : 'neutral'}>
                  {t(`status.${r.status}`)}
                </StatusChip>
              </div>
              <span className="text-sm text-muted">
                {ta(`type.${r.application.type}`)} · {t(`roundPurpose.${r.purpose}`)} ·{' '}
                {t('round.number', { n: formatNumber(r.number, lang) })} ·{' '}
                {formatDateTime(r.opened_at, lang)}
                {r.committee ? '' : ` · ${t('round.waiting')}`}
              </span>
              <span className="text-sm">
                {r.decision
                  ? t('inbox.decided', { decision: t(`choice.${r.decision}`) })
                  : r.my_vote
                    ? t('inbox.voted', { choice: t(`choice.${r.my_vote}`) })
                    : t('inbox.notVoted')}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
