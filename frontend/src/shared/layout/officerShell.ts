import { useMatches, useLocation } from 'react-router'
import { useTranslation } from 'react-i18next'
import { OFFICER_MENU, type MenuGroup, type MenuItem } from '@/apps/officer/menu'
import { useAccess } from '@/shared/auth/useAccess'
import { useMe } from '@/shared/auth/useMe'
import { visibleGroups } from './menuFilter'

export interface RouteHandle {
  /** i18n key (with namespace) for the page title, e.g. `nav:item.dashboard`. */
  titleKey?: string
}

export function usePageTitle(): string | undefined {
  const { t } = useTranslation()
  const matches = useMatches()
  const key = [...matches].reverse().find((m) => (m.handle as RouteHandle | undefined)?.titleKey)
  const titleKey = (key?.handle as RouteHandle | undefined)?.titleKey
  return titleKey ? t(titleKey) : undefined
}

/** The menu groups this user may open. Every officer layout, whatever the style, reads the menu
 * here, so the same items show for the same role in classic, nothi and poth. */
export function useOfficerGroups(): MenuGroup[] {
  const access = useAccess()
  const me = useMe()
  return visibleGroups(
    OFFICER_MENU,
    access.has,
    me.data?.organisation?.kind,
    me.data?.is_super_admin === true,
  )
}

/** The menu page an address belongs to: the longest menu path it is, or lies under. So
 * `/enforcement/new` is "File a case" alone, and `/enforcement/<id>` is the list of cases. */
export function activeMenuPath(pathname: string, groups: MenuGroup[]): string | undefined {
  return flatItems(groups)
    .map((item) => item.path)
    .filter((path) => pathname === path || (path !== '/' && pathname.startsWith(`${path}/`)))
    .sort((a, b) => b.length - a.length)[0]
}

/** For the menu links: `end` for every page but the active one, so that only one is marked as the
 * current page (a link marks itself by its beginning, and some pages lie under another). */
export function useMenuLinkEnd(groups: MenuGroup[]): (path: string) => boolean {
  const { pathname } = useLocation()
  const active = activeMenuPath(pathname, groups)
  return (path) => path === '/' || path !== active
}

/** The page's own module: the group of the active menu page, or of the module landing page
 * (`/modules/<code>`). `null` is the ungrouped top (dashboards, map). */
export function useActiveModule(groups: MenuGroup[]): MenuGroup['key'] | undefined {
  const { pathname } = useLocation()
  const landing = /^\/modules\/([a-z_]+)/.exec(pathname)?.[1]
  if (landing) return groups.find((g) => g.key === landing)?.key
  const active = activeMenuPath(pathname, groups)
  return groups.find((g) => g.items.some((item) => item.path === active))?.key
}

/** Every page of the menu as a flat list (for the command palette). */
export function flatItems(groups: MenuGroup[]): MenuItem[] {
  return groups.flatMap((g) => g.items)
}
