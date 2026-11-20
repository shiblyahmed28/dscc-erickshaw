import { useTranslation } from 'react-i18next'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/shared/components/ui/sheet'
import { useApiError } from '@/shared/api/useApiError'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAuditLog } from '../api/auditApi'
import { AuditDiff } from './AuditDiff'

interface Props {
  id: number | null
  onClose: () => void
}

export function AuditDetailSheet({ id, onClose }: Props) {
  const { t } = useTranslation('audit')
  const lang = useLang()
  const apiError = useApiError()
  const q = useAuditLog(id)
  const row = q.data

  return (
    <Sheet open={id !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{t('detail.title')}</SheetTitle>
          <SheetDescription>
            {row ? `${row.entity} · ${row.entity_id}` : t('detail.loading')}
          </SheetDescription>
        </SheetHeader>
        <div className="grid gap-4 px-4 pb-6">
          {q.isPending ? <LoadingState /> : null}
          {q.isError ? (
            <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
          ) : null}
          {row ? (
            <>
              <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[13.5px]">
                <dt className="text-muted">{t('columns.at')}</dt>
                <dd className="m-0">{formatDateTime(row.at, lang)}</dd>
                <dt className="text-muted">{t('columns.actor')}</dt>
                <dd className="m-0">{row.actor?.email ?? t('system')}</dd>
                <dt className="text-muted">{t('columns.action')}</dt>
                <dd className="m-0">
                  <StatusChip variant="neutral">{t(`action.${row.action}`)}</StatusChip>
                </dd>
                <dt className="text-muted">{t('columns.ip')}</dt>
                <dd className="m-0">{row.ip ?? '—'}</dd>
                <dt className="text-muted">{t('detail.requestId')}</dt>
                <dd className="m-0 font-mono text-[12.5px] break-all">{row.request_id || '—'}</dd>
                <dt className="text-muted">{t('detail.userAgent')}</dt>
                <dd className="m-0 break-all">{row.user_agent || '—'}</dd>
              </dl>
              <AuditDiff before={row.before} after={row.after} />
            </>
          ) : null}
        </div>
      </SheetContent>
    </Sheet>
  )
}
