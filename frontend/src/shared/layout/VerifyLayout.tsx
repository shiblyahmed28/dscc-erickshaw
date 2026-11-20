import { Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { useDocumentTitle } from './useDocumentTitle'

/** Public verify page: a single centred card, no login. */
export function VerifyLayout() {
  const { t } = useTranslation('common')
  useDocumentTitle(t('portal.verify'))
  return (
    <div className="grid min-h-dvh place-items-center p-4">
      <div className="w-full max-w-[480px] rounded-2xl border border-line bg-surface p-6">
        <div className="mb-4 flex items-center justify-between gap-3">
          <h1 className="m-0 text-lg font-semibold">{t('portal.verify')}</h1>
          <LanguageSwitch className="text-ink" />
        </div>
        <Outlet />
      </div>
    </div>
  )
}
