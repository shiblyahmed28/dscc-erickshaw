import { NavLink, Outlet } from 'react-router'
import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { ApprovalBadge } from '@/features/approvals/components/ApprovalBadge'
import { ChatWidget } from '@/features/assistant/components/ChatWidget'
import { NotificationBell } from '@/features/notify/components/NotificationBell'
import { Can } from '@/shared/auth/Can'
import { UserMenu } from '@/shared/auth/UserMenu'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { formatBanglaCalendar } from '@/shared/i18n/banglaCalendar'
import { useLang } from '@/shared/i18n/useLang'
import { UiStyleSwitch } from '@/shared/style/UiStyleSwitch'
import { cn } from '@/shared/utils/cn'
import { Footer } from './Footer'
import { GlobalSearch } from './GlobalSearch'
import { Logo } from './Logo'
import { OfficerNav } from './OfficerNav'
import { ShellDrawer } from './ShellDrawer'
import {
  flatItems,
  useActiveModule,
  useMenuLinkEnd,
  useOfficerGroups,
  usePageTitle,
} from './officerShell'
import { useDocumentTitle } from './useDocumentTitle'

/** The poth frame (X12.3): a charcoal bar with the modules as tabs, the command search and the
 * account on its right, and under it a white sub-header with the crumb, the page title and the
 * pages of the module as underline tabs. Below 820 px the modules move into a drawer. The items
 * are the classic menu's, filtered by the same permissions. */
export function PothOfficerLayout() {
  const { t } = useTranslation(['common', 'nav'])
  const lang = useLang()
  const title = usePageTitle()
  useDocumentTitle(title)
  const groups = useOfficerGroups()
  const active = useActiveModule(groups)
  const linkEnd = useMenuLinkEnd(groups)
  const current = groups.find((g) => g.key === active) ?? groups[0]
  const pages = useMemo(
    () =>
      flatItems(groups).map((i) => ({ key: i.key, label: t(`nav:item.${i.key}`), path: i.path })),
    [groups, t],
  )
  const moduleName = (key: string | null) =>
    key ? t(`nav:group.${key}`) : t('common:shell.overview')

  return (
    <div className="flex min-h-screen flex-col">
      <header
        data-shell="poth-bar"
        className="print:hidden sticky top-0 z-20 flex h-[58px] items-center gap-3 bg-top px-4 text-top-ink max-[420px]:gap-1 max-[420px]:px-2"
      >
        <ShellDrawer breakpoint={820}>
          <OfficerNav groups={groups} label={t('common:menu.main')} />
        </ShellDrawer>
        <NavLink to="/" className="flex items-center gap-2 text-inherit no-underline">
          <Logo className="size-8" />
          <b data-slot="brand-name" className="whitespace-nowrap max-[560px]:hidden">
            {t('common:shell.brand')}
          </b>
        </NavLink>
        <nav
          aria-label={t('common:menu.main')}
          className="ms-2 flex min-w-0 flex-1 items-stretch gap-1 overflow-x-auto max-[820px]:hidden"
        >
          {groups.map((g) => (
            <NavLink
              key={g.key ?? 'top'}
              to={g.key ? `/modules/${g.key}` : (g.items[0]?.path ?? '/')}
              end
              data-slot="module-tab"
              data-current={g.key === current?.key}
              className={cn(
                'inline-flex min-h-11 shrink-0 items-center gap-1.5 self-center border-b-[3px] border-transparent px-3 text-sm whitespace-nowrap text-inherit no-underline opacity-80 hover:opacity-100',
                g.key === current?.key && 'border-signal font-semibold opacity-100',
              )}
            >
              {moduleName(g.key)}
              {g.items.some((i) => i.key === 'approvals') ? <ApprovalBadge /> : null}
            </NavLink>
          ))}
        </nav>
        <div className="ms-auto flex items-center gap-2 max-[420px]:gap-1">
          <GlobalSearch pages={pages} variant="bar" />
          <NotificationBell portal="officer" />
          <LanguageSwitch className="shrink-0 max-[420px]:[&>button]:px-2" />
          <UserMenu profileHref="/profile" compact />
        </div>
      </header>
      <div
        data-shell="poth-sub"
        className="print:hidden border-b border-line bg-surface px-6 pt-3 max-[560px]:px-4"
      >
        <div className="text-xs text-muted">
          {moduleName(current?.key ?? null)} · {formatBanglaCalendar(new Date(), lang)}
        </div>
        <h1 className="m-0 text-[1.45rem] font-semibold" style={{ fontFamily: 'var(--font-head)' }}>
          {title ?? t('common:portal.officer')}
        </h1>
        {current && current.items.length > 1 ? (
          <nav
            aria-label={moduleName(current.key)}
            className="-mb-px mt-1 flex gap-5 overflow-x-auto"
          >
            {current.items.map((item) => (
              <NavLink
                key={item.key}
                to={item.path}
                end={linkEnd(item.path)}
                data-slot="page-tab"
                className={({ isActive }) =>
                  cn(
                    'inline-flex min-h-11 shrink-0 items-center gap-1 border-b-2 border-transparent text-sm whitespace-nowrap text-muted no-underline hover:text-ink',
                    isActive && 'border-ink font-semibold text-ink',
                  )
                }
              >
                {t(`nav:item.${item.key}`)}
              </NavLink>
            ))}
          </nav>
        ) : (
          <div className="h-3" />
        )}
      </div>
      <main className="mx-auto grid w-full max-w-[1440px] flex-1 content-start gap-[18px] px-6 pt-[22px] pb-2 max-[560px]:px-4">
        <Outlet />
      </main>
      <div className="print:hidden">
        <Footer extra={<UiStyleSwitch />} />
      </div>
      <Can perm="assistant.use">
        <ChatWidget portal="officer" />
      </Can>
    </div>
  )
}
