import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { useInbox, useMarkAllRead, useMarkRead } from '../api/notifyApi'
import { toRoute } from '../lib/route'
import type { Portal } from '../types'

/** Full list of the user's notifications (officer and citizen portals share it). */
export default function NotificationsPage({ portal }: { portal: Portal }) {
  const { t } = useTranslation('notify')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const [unread, setUnread] = useState(false)
  const q = useInbox(portal, { unread, limit: 100 })
  const markRead = useMarkRead(portal)
  const markAll = useMarkAllRead(portal)
  const rows = q.data?.results ?? []
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('title')}
        subtitle={t('subtitle')}
        actions={
          <Button
            variant="outline"
            className="min-h-11"
            disabled={(q.data?.unread ?? 0) === 0}
            onClick={() => markAll.mutate()}
          >
            {t('markAll')}
          </Button>
        }
      />
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" checked={unread} onChange={(e) => setUnread(e.target.checked)} />
        {t('onlyUnread')}
      </label>
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t('empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('title')}>
          {rows.map((m) => (
            <li key={m.id}>
              <button
                type="button"
                onClick={() => {
                  if (!m.read_at) markRead.mutate(m.id)
                  if (m.link) void navigate(toRoute(m.link, portal))
                }}
                className={cn(
                  'grid w-full gap-0.5 rounded-xl border border-line bg-surface p-3 text-start hover:bg-soft',
                  !m.read_at && 'border-brand',
                )}
              >
                <span className={cn(!m.read_at && 'font-semibold')}>{m.subject}</span>
                <span className="text-sm text-muted">{m.body}</span>
                <span className="text-xs text-muted">{formatDateTime(m.created_at, lang)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
