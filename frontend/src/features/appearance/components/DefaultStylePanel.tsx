import { radioKeys } from '@/shared/components/radioKeys'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useUiStyle } from '@/shared/style/context'
import { UI_STYLES } from '@/shared/style/styles'
import { cn } from '@/shared/utils/cn'
import { useSetUiSetting } from '../api/appearanceApi'

/** The default look for everyone and whether users may choose their own (two settings of the
 * Appearance group; the server keeps the default on the list on offer). */
export function DefaultStylePanel() {
  const { t } = useTranslation('settings')
  const { t: tc } = useTranslation('common')
  const apiError = useApiError()
  const { appearance } = useUiStyle()
  const change = useSetUiSetting()
  const save = (key: string, value: unknown) =>
    change.mutate(
      { key, value },
      {
        onSuccess: () => toast.success(t('appearance.default.saved')),
        onError: (e) => toast.error(apiError(e)),
      },
    )
  return (
    <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
      <h3 className="m-0 text-base font-semibold">{t('appearance.default.title')}</h3>
      <div
        role="radiogroup"
        aria-label={t('appearance.default.title')}
        className="flex flex-wrap gap-2"
      >
        {UI_STYLES.map((id) => (
          <button
            key={id}
            type="button"
            role="radio"
            onKeyDown={radioKeys}
            aria-checked={appearance.default === id}
            disabled={change.isPending}
            onClick={() => appearance.default !== id && save('UI_STYLE_DEFAULT', id)}
            className={cn(
              'inline-flex min-h-11 items-center gap-2 rounded-lg border px-3 text-sm',
              appearance.default === id ? 'border-ink bg-soft font-semibold' : 'border-line',
            )}
          >
            <span aria-hidden data-ui-preview={id} />
            {tc(`style.${id}`)}
            {appearance.default === id ? (
              <span className="text-xs text-muted">· {t('appearance.default.current')}</span>
            ) : null}
          </button>
        ))}
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={appearance.user_switch}
          disabled={change.isPending}
          onChange={(e) => save('UI_STYLE_USER_SWITCH', e.target.checked)}
        />
        {t('appearance.default.userSwitch')}
      </label>
    </section>
  )
}
