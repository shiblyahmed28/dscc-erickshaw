import { useTranslation } from 'react-i18next'
import { NavLink } from 'react-router'
import { cn } from '@/shared/utils/cn'

const ITEMS = [
  { to: '/home', key: 'home' },
  { to: '/applications', key: 'applications' },
  { to: '/vehicles', key: 'vehicles' },
  { to: '/licences', key: 'licences' },
  { to: '/dues', key: 'dues' },
  { to: '/profile', key: 'profile' },
] as const

/** Six big tabs that fit a 360 px phone without scrolling (X3.1 added "আমার লাইসেন্স"). */
export function CitizenNav() {
  const { t } = useTranslation('citizen')
  return (
    <nav aria-label={t('nav.label')} className="grid grid-cols-6 gap-1 rounded-xl bg-soft p-1">
      {ITEMS.map(({ to, key }) => (
        <NavLink
          key={to}
          to={to}
          className={({ isActive }) =>
            cn(
              'grid min-h-11 place-items-center rounded-lg px-1 text-center text-[13px] leading-tight no-underline',
              isActive ? 'bg-surface font-semibold shadow-sm' : 'text-muted',
            )
          }
        >
          {t(`nav.${key}`)}
        </NavLink>
      ))}
    </nav>
  )
}
