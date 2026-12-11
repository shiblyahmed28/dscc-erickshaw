import { Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import { UserMenu } from '@/shared/auth/UserMenu'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { useDocumentTitle } from './useDocumentTitle'

/** Full-height, minimal header, large touch targets (field PWA). */
export function FieldLayout() {
  const { t } = useTranslation('common')
  useDocumentTitle(t('portal.field'))
  return (
    <div className="flex min-h-dvh flex-col" data-portal="field">
      <header className="flex items-center gap-3 bg-top px-4 py-3 text-top-ink">
        <h1 className="m-0 flex-1 text-lg font-semibold">{t('portal.field')}</h1>
        <LanguageSwitch />
        <UserMenu />
      </header>
      <main className="flex flex-1 flex-col p-4">
        <Outlet />
      </main>
    </div>
  )
}
