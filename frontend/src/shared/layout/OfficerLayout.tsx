import { NavLink, Outlet, useMatches } from 'react-router'
import { useTranslation } from 'react-i18next'
import { OFFICER_MENU, type MenuGroup, type MenuItem } from '@/apps/officer/menu'
import { MenuModule } from '@/features/modules/components/MenuModule'
import { useCollapsed } from '@/features/modules/components/useCollapsed'
import { ChatWidget } from '@/features/assistant/components/ChatWidget'
import { Can } from '@/shared/auth/Can'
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
import { visibleGroups } from './menuFilter'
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

function MenuLink({ item: { key, path, icon: Icon } }: { item: MenuItem }) {
  const { t } = useTranslation(['nav', 'common'])
  return (
    <NavLink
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
  )
}

function Sidebar({ groups: allGroups }: { groups: MenuGroup[] }) {
  const { t } = useTranslation(['nav', 'common'])
  const access = useAccess()
  const me = useMe()
  const collapsed = useCollapsed()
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
        {groups.map((group) => {
          const links = group.items.map((item) => <MenuLink key={item.key} item={item} />)
          return group.key ? (
            <MenuModule
              key={group.key}
              module={group.key}
              collapsed={collapsed.isClosed(group.key)}
              onToggle={() => group.key && collapsed.toggle(group.key)}
            >
              {links}
            </MenuModule>
          ) : (
            <div key="root" className="max-[820px]:flex max-[820px]:shrink-0 max-[820px]:gap-1">
              {links}
            </div>
          )
        })}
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
      <div className="flex min-h-screen flex-col pb-20 print:pb-0">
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
        <Can perm="assistant.use">
          <ChatWidget portal="officer" />
        </Can>
      </div>
    </div>
  )
}
