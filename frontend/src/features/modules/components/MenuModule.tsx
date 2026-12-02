import { ChevronDown } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink } from 'react-router'
import { cn } from '@/shared/utils/cn'

/** One module group of the sidebar: its name opens the module's landing page, the chevron hides
 * the pages (on a wide screen; the narrow bar always shows them). */
export function MenuModule({
  module,
  collapsed,
  onToggle,
  children,
}: {
  module: string
  collapsed: boolean
  onToggle: () => void
  children: ReactNode
}) {
  const { t } = useTranslation('nav')
  const name = t(`group.${module}`)
  const listId = `menu-${module}`
  return (
    <div className="max-[820px]:flex max-[820px]:shrink-0 max-[820px]:gap-1">
      <div className="flex items-center justify-between gap-1 pt-2 max-[820px]:hidden">
        <NavLink
          to={`/modules/${module}`}
          className={({ isActive }) =>
            cn(
              'flex min-h-11 flex-1 items-center rounded-lg px-3 text-xs text-inherit no-underline opacity-75 hover:bg-side-active/60',
              isActive && 'bg-side-active font-semibold opacity-100',
            )
          }
        >
          {name}
        </NavLink>
        <button
          type="button"
          aria-label={t('module.collapse', { module: name })}
          aria-expanded={!collapsed}
          aria-controls={listId}
          onClick={onToggle}
          className="grid size-11 flex-none place-items-center rounded-lg border-0 bg-transparent text-inherit hover:bg-side-active/60"
        >
          <ChevronDown
            aria-hidden
            className={cn('size-4 transition-transform', collapsed && '-rotate-90')}
          />
        </button>
      </div>
      <div
        id={listId}
        className={cn(
          'max-[820px]:flex max-[820px]:shrink-0 max-[820px]:gap-1',
          collapsed && 'min-[821px]:hidden',
        )}
      >
        {children}
      </div>
    </div>
  )
}
