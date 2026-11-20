import { Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import { UserMenu } from '@/shared/auth/UserMenu'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { Footer } from './Footer'
import { useDocumentTitle } from './useDocumentTitle'

/** Top bar only, centred content (max 960 px), large touch targets, mobile first. */
export function CitizenLayout() {
  const { t } = useTranslation('common')
  useDocumentTitle(t('portal.citizen'))
  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center gap-3 bg-top px-4 py-3 text-top-ink">
        <div
          aria-hidden
          className="grid size-10 flex-none place-items-center rounded-full bg-white shadow-[inset_0_0_0_3px_var(--accent)]"
        >
          <b className="text-[11px] text-[#006a4e]">{t('app.emblem')}</b>
        </div>
        <h1 className="m-0 flex-1 text-lg font-semibold">{t('portal.citizen')}</h1>
        <LanguageSwitch />
        <UserMenu />
      </header>
      <main className="mx-auto grid w-full max-w-[960px] flex-1 content-start gap-4 px-4 py-6">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
