import { FileText, Home, PlusCircle, User, Wallet, type LucideIcon } from 'lucide-react'
import { useContext } from 'react'
import { AuthContext } from 'react-oidc-context'
import { NavLink, Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import { ChatWidget } from '@/features/assistant/components/ChatWidget'
import { NotificationBell } from '@/features/notify/components/NotificationBell'
import { UserMenu } from '@/shared/auth/UserMenu'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { CitizenStyleSwitch } from '@/shared/style/CitizenStyleSwitch'
import type { UiStyle } from '@/shared/style/styles'
import { cn } from '@/shared/utils/cn'
import { CITIZEN_NAV } from './citizenNav'
import { Footer } from './Footer'
import { Logo } from './Logo'
import { useDocumentTitle } from './useDocumentTitle'

/** The five on the phone's bottom bar (poth). */
const TABS: { key: string; path: string; icon: LucideIcon }[] = [
  { key: 'home', path: '/home', icon: Home },
  { key: 'applications', path: '/applications', icon: FileText },
  { key: 'apply', path: '/apply', icon: PlusCircle },
  { key: 'dues', path: '/dues', icon: Wallet },
  { key: 'profile', path: '/profile', icon: User },
]

/** The citizen frame of nothi and poth (X12.3). Poth: a white bar with the logo, pill navigation
 * and the avatar, and a bottom tab bar on a phone. Nothi: a paper bar over a ruled line of text
 * links, like a register's tabs. A visitor who is not signed in sees the bar without the links. */
export function CitizenShell({ style }: { style: Exclude<UiStyle, 'classic'> }) {
  const { t } = useTranslation('common')
  const signedIn = useContext(AuthContext)?.isAuthenticated === true
  useDocumentTitle(t('portal.citizen'))
  const poth = style === 'poth'
  return (
    <div className="flex min-h-screen flex-col pb-20 print:pb-0" data-portal="citizen">
      <header
        data-shell={`${style}-citizen-bar`}
        className={cn(
          'flex items-center gap-3 border-b border-line bg-top px-4 py-2.5 text-top-ink',
          // on a phone the title fills the first row, so the bell cannot cover it (as in classic)
          !poth && 'max-sm:flex-wrap max-sm:justify-end',
        )}
      >
        <Logo className="size-10" />
        <h1
          className={cn(
            'm-0 flex-1 text-lg font-semibold',
            !poth && 'max-sm:basis-[calc(100%-3.25rem)]',
          )}
          style={{ fontFamily: 'var(--font-head)' }}
        >
          {t('portal.citizen')}
        </h1>
        {poth && signedIn ? (
          <nav aria-label={t('menu.main')} className="flex flex-wrap gap-1.5 max-[640px]:hidden">
            {CITIZEN_NAV.map((item) => (
              <NavLink
                key={item.key}
                to={item.path}
                data-slot="pill"
                className={({ isActive }) =>
                  cn(
                    'inline-flex min-h-11 items-center rounded-full px-4 text-sm text-inherit no-underline hover:bg-soft',
                    isActive && 'bg-ink font-semibold text-surface hover:bg-ink',
                  )
                }
              >
                {t(`citizenNav.${item.key}`)}
              </NavLink>
            ))}
          </nav>
        ) : null}
        <NotificationBell portal="citizen" />
        <LanguageSwitch />
        <UserMenu {...(poth ? { compact: true, profileHref: '/profile' } : {})} />
      </header>
      {!poth && signedIn ? (
        <nav
          aria-label={t('menu.main')}
          data-shell="nothi-citizen-tabs"
          className="flex gap-5 overflow-x-auto border-b border-line bg-surface px-4 max-[640px]:hidden"
        >
          {CITIZEN_NAV.map((item) => (
            <NavLink
              key={item.key}
              to={item.path}
              data-slot="page-tab"
              className={({ isActive }) =>
                cn(
                  'inline-flex min-h-11 shrink-0 items-center border-b-2 border-transparent text-sm whitespace-nowrap text-muted no-underline hover:text-ink',
                  isActive && 'border-brand font-semibold text-ink',
                )
              }
            >
              {t(`citizenNav.${item.key}`)}
            </NavLink>
          ))}
        </nav>
      ) : null}
      <main className="mx-auto grid w-full max-w-[960px] flex-1 content-start gap-4 px-4 py-6 max-[640px]:pb-24">
        <Outlet />
      </main>
      <Footer extra={<CitizenStyleSwitch />} />
      <ChatWidget portal="citizen" />
      {poth && signedIn ? (
        <nav
          aria-label={t('shell.tabs')}
          data-shell="poth-tabbar"
          data-slot="tab-bar"
          className="fixed inset-x-0 bottom-0 z-30 hidden grid-cols-5 border-t border-line bg-surface max-[640px]:grid print:hidden"
        >
          {TABS.map(({ key, path, icon: Icon }) => (
            <NavLink
              key={key}
              to={path}
              data-slot="tab"
              className={({ isActive }) =>
                cn(
                  'grid min-h-14 place-items-center content-center gap-0.5 text-[11px] text-muted no-underline',
                  isActive && 'font-semibold text-ink',
                )
              }
            >
              <Icon aria-hidden className="size-5" />
              {t(`citizenNav.${key}`)}
            </NavLink>
          ))}
        </nav>
      ) : null}
    </div>
  )
}
