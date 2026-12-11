import type { ReactNode } from 'react'
import { cn } from '@/shared/utils/cn'

interface Props {
  title: string
  subtitle?: string
  actions?: ReactNode
  /** A short line above the title (a section or file reference). */
  kicker?: ReactNode
  className?: string
}

export function PageHeader({ title, subtitle, actions, kicker, className }: Props) {
  return (
    <div
      data-slot="page-header"
      className={cn('flex flex-wrap items-end justify-between gap-3', className)}
    >
      <div>
        {kicker ? <p data-slot="page-kicker">{kicker}</p> : null}
        <h2 className="m-0 text-[clamp(22px,2.6vw,30px)] leading-tight font-semibold">{title}</h2>
        {subtitle ? <p className="mt-1 text-sm text-muted">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
    </div>
  )
}
