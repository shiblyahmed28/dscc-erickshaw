import { useTranslation } from 'react-i18next'
import { useUiStyle } from '@/shared/style/context'
import { cn } from '@/shared/utils/cn'
import { SKINS, useTheme } from './ThemeProvider'

/** Footer segmented control: DSCC / Light / Dark. Skins belong to the classic style only. */
export function ThemeSwitch({ className }: { className?: string }) {
  const { t } = useTranslation('common')
  const { skin, setSkin } = useTheme()
  const { style } = useUiStyle()
  if (style !== 'classic') return null

  return (
    <div
      role="radiogroup"
      aria-label={t('theme.label')}
      className={cn(
        'inline-flex overflow-hidden rounded-lg border border-line text-ink',
        className,
      )}
    >
      {SKINS.map((s) => (
        <button
          key={s}
          type="button"
          role="radio"
          aria-checked={skin === s}
          onClick={() => setSkin(s)}
          className={cn(
            'min-h-11 px-3 text-sm',
            skin === s ? 'bg-soft font-semibold' : 'bg-transparent hover:bg-soft/60',
          )}
        >
          {t(`theme.${s}`)}
        </button>
      ))}
    </div>
  )
}
