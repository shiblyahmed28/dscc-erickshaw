import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRestore, useVersions } from '../api/homepageApi'

/** Published versions, newest first; restoring one copies it into the draft (publish to go live). */
export function HistoryPanel({ live }: { live: number | null }) {
  const { t, i18n } = useTranslation('homepage')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const versions = useVersions()
  const restore = useRestore()
  const [pending, setPending] = useState<number | null>(null)
  const rows = versions.data?.versions ?? []
  return (
    <div className="grid gap-3">
      {rows.length === 0 ? <p className="m-0 text-sm text-muted">{t('history.none')}</p> : null}
      <ul className="m-0 grid list-none gap-2 p-0">
        {rows.map((v) => (
          <li
            key={v.version}
            className="flex flex-wrap items-center gap-3 rounded-lg border border-line p-3"
          >
            <span className="font-semibold">v{formatNumber(v.version, lang)}</span>
            {v.version === live ? (
              <span className="rounded bg-soft px-2 py-0.5 text-xs">{t('history.live')}</span>
            ) : null}
            <span className="text-sm text-muted">
              {formatDate(v.published_at, i18n.language === 'bn' ? 'bn' : 'en')}
              {v.published_by ? ` · ${v.published_by}` : ''}
            </span>
            <span className="min-w-0 flex-1 truncate text-sm">{v.note}</span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!access.has('homepage.publish')}
              onClick={() => setPending(v.version)}
            >
              {t('history.restore')}
            </Button>
          </li>
        ))}
      </ul>
      <ConfirmDialog
        open={pending !== null}
        title={t('history.restoreTitle', { version: pending ?? 0 })}
        description={t('history.restoreText')}
        onCancel={() => setPending(null)}
        onConfirm={() => {
          const version = pending
          setPending(null)
          if (version === null) return
          restore.mutate(version, {
            onSuccess: () => toast.success(t('history.restored', { version })),
            onError: (e) => toast.error(apiError(e)),
          })
        }}
      />
    </div>
  )
}
