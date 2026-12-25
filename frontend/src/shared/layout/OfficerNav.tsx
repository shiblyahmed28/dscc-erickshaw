import { NavLink } from 'react-router'
import { useTranslation } from 'react-i18next'
import type { MenuGroup } from '@/apps/officer/menu'
import { ApprovalBadge } from '@/features/approvals/components/ApprovalBadge'
import { cn } from '@/shared/utils/cn'
import { useMenuLinkEnd } from './officerShell'

/** The whole menu as text: each module's name (a link to its landing page) over its pages. Used by
 * the nothi rail and by the drawers of both new shells; the groups come from `useOfficerGroups`. */
export function OfficerNav({ groups, label }: { groups: MenuGroup[]; label: string }) {
  const { t } = useTranslation('nav')
  const linkEnd = useMenuLinkEnd(groups)
  return (
    <nav aria-label={label} className="grid gap-4">
      {groups.map((group) => (
        <div key={group.key ?? 'top'} className="grid gap-0.5">
          {group.key ? (
            <NavLink
              to={`/modules/${group.key}`}
              data-slot="nav-heading"
              className="px-3 pt-1 pb-1 text-xs font-semibold tracking-wide text-inherit no-underline opacity-70 hover:opacity-100"
            >
              {t(`group.${group.key}`)}
            </NavLink>
          ) : null}
          {group.items.map((item) => (
            <NavLink
              key={item.key}
              to={item.path}
              end={linkEnd(item.path)}
              data-slot="nav-item"
              className={({ isActive }) =>
                cn(
                  'flex min-h-11 items-center gap-2 border-l-[3px] border-transparent px-3 py-2 text-[14.5px] text-inherit no-underline hover:bg-side-active/60',
                  isActive && 'border-signal bg-side-active font-semibold',
                )
              }
            >
              <span>{t(`item.${item.key}`)}</span>
              {item.key === 'approvals' ? <ApprovalBadge /> : null}
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  )
}
