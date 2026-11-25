import { useTranslation } from 'react-i18next'
import { EmptyState } from '@/shared/components/EmptyState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useSmsOutbox } from '../api/notifyApi'

/** Development page: the SMS the mock provider "sent" (one-time codes, links, notifications). */
export default function SmsOutboxPage() {
  const { t } = useTranslation('notify')
  const lang = useLang()
  const outbox = useSmsOutbox()
  if (outbox.isPending) return <LoadingState />
  if (outbox.isError)
    return <EmptyState title={t('outbox.unavailable')} description={t('outbox.unavailableHelp')} />
  const rows = outbox.data.results
  return (
    <div className="grid gap-4">
      <PageHeader title={t('outbox.title')} subtitle={t('outbox.subtitle')} />
      <div>
        <Button variant="outline" className="min-h-11" onClick={() => void outbox.refetch()}>
          {t('outbox.refresh')}
        </Button>
      </div>
      {rows.length === 0 ? (
        <EmptyState title={t('outbox.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {rows.map((r) => (
            <li key={r.id} className="rounded-xl border border-line bg-surface p-3">
              <div className="flex flex-wrap justify-between gap-2 text-sm text-muted">
                <span>
                  {t('outbox.to')} <strong>{r.to}</strong> · {t('outbox.sender')} {r.sender}
                </span>
                <span>{formatDateTime(r.created_at, lang)}</span>
              </div>
              <p className="m-0 mt-1 whitespace-pre-wrap">{r.text}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
