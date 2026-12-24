import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { apiFetch } from '@/shared/api/client'
import { cn } from '@/shared/utils/cn'
import { useUiStyle } from './context'
import type { UiStyle } from './styles'
import { PREFERENCES_QUERY_KEY } from './preferences'

/** "Look: classic · City File · Path", with a small picture of each. Only a signed-in user sees
 * it; nothing is shown when the administrator does not let users choose. */
export function UiStyleSwitch({ className }: { className?: string }) {
  const { t } = useTranslation('common')
  const { style, appearance, choose } = useUiStyle()
  const queryClient = useQueryClient()
  if (!appearance.user_switch || appearance.enabled.length < 2) return null

  const pick = (next: UiStyle) => {
    choose(next)
    queryClient.setQueriesData({ queryKey: PREFERENCES_QUERY_KEY }, (old: object | undefined) =>
      old ? { ...old, ui_style: next } : old,
    )
    apiFetch('/iam/me/preferences/', { method: 'PATCH', body: { ui_style: next } }).catch(() => {
      toast.warning(t('style.notSaved')) // the choice still applies in this browser
    })
  }

  return (
    <div
      role="radiogroup"
      aria-label={t('style.label')}
      className={cn('flex flex-wrap items-center gap-2 text-ink', className)}
    >
      <span aria-hidden className="text-sm text-muted">
        {t('style.label')}:
      </span>
      {appearance.enabled.map((id) => (
        <button
          key={id}
          type="button"
          role="radio"
          aria-checked={style === id}
          onClick={() => pick(id)}
          className={cn(
            'inline-flex min-h-11 items-center gap-2 rounded-lg border border-line px-3 text-sm',
            style === id ? 'bg-soft font-semibold' : 'bg-transparent hover:bg-soft/60',
          )}
        >
          <span aria-hidden data-ui-preview={id} />
          {t(`style.${id}`)}
        </button>
      ))}
    </div>
  )
}
