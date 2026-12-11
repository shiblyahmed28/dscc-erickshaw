import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useLang } from '@/shared/i18n/useLang'
import { toBnDigits } from '@/shared/i18n/format'
import { ThemeSwitch } from '@/shared/theme/ThemeSwitch'
import { cn } from '@/shared/utils/cn'
import { useBackendStatus } from '@/shared/useBackendStatus'

const DOT = { checking: 'bg-muted', ok: 'bg-good', down: 'bg-bad' } as const

/** Copyright, version, backend status and the skin switch of the classic style; `extra` is what a
 * portal adds beside it. */
export function Footer({ extra }: { extra?: ReactNode }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const status = useBackendStatus()
  const year = new Date().getFullYear()
  const version = import.meta.env.VITE_APP_VERSION ?? 'dev'

  return (
    <footer className="flex flex-wrap items-center justify-between gap-3 px-6 pt-4 pb-5 text-[13px] text-muted">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <span>{t('footer.copyright', { year: lang === 'bn' ? toBnDigits(year) : year })}</span>
        <span>{t('footer.version', { version })}</span>
        <span className="inline-flex items-center gap-1.5" role="status">
          <span aria-hidden className={cn('size-2.5 rounded-full', DOT[status])} />
          {t('footer.backend.label')}: {t(`footer.backend.${status}`)}
        </span>
      </div>
      {extra}
      <ThemeSwitch />
    </footer>
  )
}
