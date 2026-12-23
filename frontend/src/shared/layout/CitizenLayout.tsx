import { Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import { UserMenu } from '@/shared/auth/UserMenu'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { ChatWidget } from '@/features/assistant/components/ChatWidget'
import { NotificationBell } from '@/features/notify/components/NotificationBell'
import { CitizenStyleSwitch } from '@/shared/style/CitizenStyleSwitch'
import { useUiStyle } from '@/shared/style/context'
import { CitizenShell } from './CitizenShell'
import { Footer } from './Footer'
import { Logo } from './Logo'
import { useDocumentTitle } from './useDocumentTitle'

/** Top bar only, centred content (max 960 px), large touch targets, mobile first. Nothi and poth
 * have their own frame (`CitizenShell`, X12.3); classic is the one below, unchanged. */
export function CitizenLayout() {
  const { style } = useUiStyle()
  if (style !== 'classic') return <CitizenShell style={style} />
  return <ClassicCitizenLayout />
}

function ClassicCitizenLayout() {
  const { t } = useTranslation('common')
  useDocumentTitle(t('portal.citizen'))
  return (
    <div className="flex min-h-screen flex-col pb-20 print:pb-0">
      <header className="flex flex-wrap items-center gap-3 bg-top px-4 py-3 text-top-ink max-sm:justify-end">
        <Logo className="size-10" />
        {/* on a phone the title fills the first row, so the buttons cannot cover it */}
        <h1 className="m-0 flex-1 text-lg font-semibold max-sm:basis-[calc(100%-3.25rem)]">
          {t('portal.citizen')}
        </h1>
        <NotificationBell portal="citizen" />
        <LanguageSwitch />
        <UserMenu />
      </header>
      <main className="mx-auto grid w-full max-w-[960px] flex-1 content-start gap-4 px-4 py-6">
        <Outlet />
      </main>
      <Footer extra={<CitizenStyleSwitch />} />
      <ChatWidget portal="citizen" />
    </div>
  )
}
