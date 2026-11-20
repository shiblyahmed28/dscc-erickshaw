import { useTranslation } from 'react-i18next'
import { cn } from '@/shared/utils/cn'
import { changeLanguage } from '.'
import type { Lang } from './format'

const OPTIONS: { lang: Lang; label: string }[] = [
  { lang: 'bn', label: 'বাং' },
  { lang: 'en', label: 'EN' },
]

/** `বাং | EN` segmented control for the top bar. */
export function LanguageSwitch({ className }: { className?: string }) {
  const { t, i18n } = useTranslation('common')

  return (
    <div
      role="radiogroup"
      aria-label={t('language.label')}
      className={cn(
        'inline-flex overflow-hidden rounded-lg border border-current/35 text-inherit',
        className,
      )}
    >
      {OPTIONS.map(({ lang, label }) => (
        <button
          key={lang}
          type="button"
          role="radio"
          aria-checked={i18n.language === lang}
          lang={lang}
          onClick={() => void changeLanguage(lang)}
          className={cn(
            'min-h-11 px-3',
            i18n.language === lang ? 'bg-current/15 font-semibold' : 'bg-transparent',
          )}
        >
          {label}
        </button>
      ))}
    </div>
  )
}
