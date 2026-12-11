import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Inbox } from 'lucide-react'

interface Props {
  title?: string
  description?: string
  action?: ReactNode
}

export function EmptyState({ title, description, action }: Props) {
  const { t } = useTranslation('common')
  return (
    <div
      data-slot="empty-state"
      className="grid place-items-center gap-2 rounded-xl border border-dashed border-line p-8 text-center"
    >
      <Inbox aria-hidden className="size-8 text-muted" />
      <p className="m-0 font-semibold">{title ?? t('state.empty')}</p>
      {description ? <p className="m-0 text-sm text-muted">{description}</p> : null}
      {action}
    </div>
  )
}
