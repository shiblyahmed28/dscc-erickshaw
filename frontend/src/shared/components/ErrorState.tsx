import { useTranslation } from 'react-i18next'
import { TriangleAlert } from 'lucide-react'
import { Button } from '@/shared/components/ui/button'

interface Props {
  title?: string
  message?: string
  requestId?: string | undefined
  onRetry?: () => void
}

export function ErrorState({ title, message, requestId, onRetry }: Props) {
  const { t } = useTranslation(['common', 'errors'])
  return (
    <div
      role="alert"
      data-slot="error-state"
      className="grid place-items-center gap-2 rounded-xl border border-line bg-surface p-8 text-center"
    >
      <TriangleAlert aria-hidden className="size-8 text-bad" />
      <p className="m-0 font-semibold">{title ?? t('errors:generic.title')}</p>
      {message ? <p className="m-0 text-sm text-muted">{message}</p> : null}
      {requestId ? (
        <p className="m-0 text-xs text-muted">{t('errors:requestId', { id: requestId })}</p>
      ) : null}
      {onRetry ? (
        <Button variant="outline" onClick={onRetry}>
          {t('common:state.retry')}
        </Button>
      ) : null}
    </div>
  )
}
