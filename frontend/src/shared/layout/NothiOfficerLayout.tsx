import { Outlet } from 'react-router'
import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { ChatWidget } from '@/features/assistant/components/ChatWidget'
import { NotificationBell } from '@/features/notify/components/NotificationBell'
import { Can } from '@/shared/auth/Can'
import { UserMenu } from '@/shared/auth/UserMenu'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { formatBanglaCalendar } from '@/shared/i18n/banglaCalendar'
import { useLang } from '@/shared/i18n/useLang'
import { UiStyleSwitch } from '@/shared/style/UiStyleSwitch'
import { Brand } from './Brand'
import { Footer } from './Footer'
import { GlobalSearch } from './GlobalSearch'
import { OfficerNav } from './OfficerNav'
import { ShellDrawer } from './ShellDrawer'
import { flatItems, useOfficerGroups, usePageTitle } from './officerShell'
import { useDocumentTitle } from './useDocumentTitle'

/** The nothi frame (X12.3): a dark ink rail of text, module headings and a marigold bar on the
 * page you are on; a paper top bar with the Bangla and English date, the search, the language and
 * the account. Below 900 px the rail becomes a drawer. */
export function NothiOfficerLayout() {
  const { t } = useTranslation(['common', 'nav'])
  const lang = useLang()
  const title = usePageTitle()
  useDocumentTitle(title)
  const groups = useOfficerGroups()
  const pages = useMemo(
    () =>
      flatItems(groups).map((i) => ({ key: i.key, label: t(`nav:item.${i.key}`), path: i.path })),
    [groups, t],
  )
  const now = new Date()
  const english = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Dhaka',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(now)

  return (
    <div className="grid min-h-screen grid-cols-[250px_minmax(0,1fr)] max-[900px]:grid-cols-1">
      <aside
        data-shell="nothi-rail"
        className="print:hidden sticky top-0 h-screen overflow-auto border-r border-line bg-side px-2 py-[18px] text-side-ink max-[900px]:hidden"
      >
        <Brand />
        <OfficerNav groups={groups} label={t('common:menu.main')} />
      </aside>
      <div className="flex min-h-screen flex-col">
        <header
          data-shell="nothi-bar"
          className="print:hidden sticky top-0 z-10 flex items-center gap-3 border-b border-line bg-top px-6 py-2 text-top-ink max-[560px]:px-3"
        >
          <ShellDrawer breakpoint={900}>
            <Brand />
            <OfficerNav groups={groups} label={t('common:menu.main')} />
          </ShellDrawer>
          <div className="grid flex-1 leading-tight" data-slot="date">
            <span className="font-semibold">{formatBanglaCalendar(now, lang)}</span>
            <span className="text-xs text-muted max-[560px]:hidden">{english}</span>
          </div>
          <GlobalSearch pages={pages} variant="bar" />
          <NotificationBell portal="officer" />
          <LanguageSwitch />
          <div className="max-[640px]:hidden">
            <UserMenu profileHref="/profile" detailed />
          </div>
          <div className="hidden max-[640px]:block">
            <UserMenu profileHref="/profile" compact avatarTestId="user-avatar" />
          </div>
        </header>
        <main className="mx-auto grid w-full max-w-[1440px] flex-1 content-start gap-[18px] px-6 pt-[22px] pb-2 max-[560px]:px-3">
          <h1 className="m-0 text-2xl font-semibold" style={{ fontFamily: 'var(--font-head)' }}>
            {title ?? t('common:portal.officer')}
          </h1>
          <Outlet />
        </main>
        <div className="print:hidden">
          <Footer extra={<UiStyleSwitch />} />
        </div>
        <Can perm="assistant.use">
          <ChatWidget portal="officer" />
        </Can>
      </div>
    </div>
  )
}
