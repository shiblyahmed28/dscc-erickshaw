import { useTranslation } from 'react-i18next'
import { Loader2 } from 'lucide-react'

export function LoadingState({ label }: { label?: string }) {
  const { t } = useTranslation('common')
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-center gap-2 p-8 text-muted"
    >
      <Loader2 aria-hidden className="size-5 animate-spin" />
      <span>{label ?? t('state.loading')}</span>
    </div>
  )
}
