import { NavLink, Outlet, useMatches } from 'react-router'
import { useTranslation } from 'react-i18next'
import { OFFICER_MENU, type MenuGroup } from '@/apps/officer/menu'
import { useAccess } from '@/shared/auth/useAccess'
import { useMe } from '@/shared/auth/useMe'
import { ApprovalBadge } from '@/features/approvals/components/ApprovalBadge'
import { UserMenu } from '@/shared/auth/UserMenu'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import { cn } from '@/shared/utils/cn'
import { NotificationBell } from '@/features/notify/components/NotificationBell'
import { Brand } from './Brand'
import { Footer } from './Footer'
import { GlobalSearch } from './GlobalSearch'
import { useDocumentTitle } from './useDocumentTitle'

export interface RouteHandle {
  /** i18n key (with namespace) for the page title, e.g. `nav:item.dashboard`. */
  titleKey?: string
}

function usePageTitle(): string | undefined {
  const { t } = useTranslation()
  const matches = useMatches()
  const key = [...matches].reverse().find((m) => (m.handle as RouteHandle | undefined)?.titleKey)
  const titleKey = (key?.handle as RouteHandle | undefined)?.titleKey
  return titleKey ? t(titleKey) : undefined
}

/** Only the items the user may open; groups left empty disappear (UX only: the API enforces). */
function visibleGroups(
  groups: MenuGroup[],
  has: (code: string) => boolean,
  organisationKind?: string,
  superAdmin = false,
): MenuGroup[] {
  return groups
    .map((g) => ({
      ...g,
      items: g.items.filter(
        (i) =>
          [i.permission].flat().some(has) &&
          (!i.organisationKind || superAdmin || i.organisationKind === organisationKind),
      ),
    }))
    .filter((g) => g.items.length > 0)
}

function Sidebar({ groups: allGroups }: { groups: MenuGroup[] }) {
  const { t } = useTranslation(['nav', 'common'])
  const access = useAccess()
  const me = useMe()
  const groups = visibleGroups(
    allGroups,
    access.has,
    me.data?.organisation?.kind,
    me.data?.is_super_admin === true,
  )
  return (
    <aside className="print:hidden sticky top-0 h-screen overflow-auto border-r border-line bg-side px-3 py-[18px] text-side-ink max-[820px]:static max-[820px]:h-auto max-[820px]:border-r-0">
      <Brand />
      <nav
        aria-label={t('common:menu.main')}
        className="max-[820px]:flex max-[820px]:gap-1 max-[820px]:overflow-x-auto"
      >
        {groups.map((group) => (
          <div
            key={group.key ?? 'root'}
            className="max-[820px]:flex max-[820px]:shrink-0 max-[820px]:gap-1"
          >
            {group.key ? (
              <div className="px-3 pt-3.5 pb-1 text-xs opacity-65 max-[820px]:hidden">
                {t(`nav:group.${group.key}`)}
              </div>
            ) : null}
            {group.items.map(({ key, path, icon: Icon }) => (
              <NavLink
                key={key}
                to={path}
                end={path === '/'}
                className={({ isActive }) =>
                  cn(
                    'flex min-h-11 shrink-0 items-center gap-2.5 rounded-lg px-3 py-2.5 text-[14.5px] whitespace-nowrap text-inherit no-underline hover:bg-side-active/60',
                    isActive && 'bg-side-active font-semibold',
                  )
                }
              >
                <Icon aria-hidden className="size-[18px] flex-none" />
                <span>{t(`nav:item.${key}`)}</span>
                {key === 'approvals' ? <ApprovalBadge /> : null}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
    </aside>
  )
}

export function OfficerLayout() {
  const { t } = useTranslation('common')
  const title = usePageTitle()
  useDocumentTitle(title)

  return (
    <div className="grid min-h-screen grid-cols-[240px_minmax(0,1fr)] max-[820px]:grid-cols-1">
      <Sidebar groups={OFFICER_MENU} />
      <div className="flex min-h-screen flex-col">
        <header className="print:hidden sticky top-0 z-10 flex items-center gap-3 border-b border-line bg-top px-6 py-2.5 text-top-ink">
          <h1 className="m-0 flex-1 text-lg font-semibold">{title ?? t('portal.officer')}</h1>
          <GlobalSearch />
          <NotificationBell portal="officer" />
          <LanguageSwitch />
          <UserMenu profileHref="/profile" detailed />
        </header>
        <main className="mx-auto grid w-full max-w-[1440px] flex-1 content-start gap-[18px] px-6 pt-[22px] pb-2">
          <Outlet />
        </main>
        <div className="print:hidden">
          <Footer />
        </div>
      </div>
    </div>
  )
}
