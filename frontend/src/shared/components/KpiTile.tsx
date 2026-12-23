import type { ReactNode } from 'react'
import { cn } from '@/shared/utils/cn'

interface Props {
  label: string
  /** Already formatted (use shared/i18n/format.ts). */
  value: string
  delta?: string
  deltaTone?: 'up' | 'down' | 'neutral'
  /** Highlighted (brand-filled) tile. */
  hero?: boolean
  /** Small tag such as "Sample" shown next to the label. */
  tag?: ReactNode
  onClick?: () => void
  className?: string
}

const TONE = { up: 'text-good', down: 'text-bad', neutral: 'text-muted' } as const

export function KpiTile({
  label,
  value,
  delta,
  deltaTone = 'neutral',
  hero,
  tag,
  onClick,
  className,
}: Props) {
  const classes = cn(
    'block w-full rounded-xl border p-4 text-left transition-transform',
    hero ? 'border-brand bg-brand text-primary-foreground' : 'border-line bg-surface',
    onClick && 'hover:-translate-y-0.5 hover:border-brand',
    className,
  )
  const body = (
    <>
      <div
        className={cn(
          'flex items-center gap-2 text-[13px]',
          hero ? 'text-primary-foreground' : 'text-muted',
        )}
      >
        <span>{label}</span>
        {tag ? <span className="rounded-full bg-soft px-2 text-xs text-muted">{tag}</span> : null}
      </div>
      <div className="my-0.5 text-[clamp(24px,2.4vw,30px)] leading-tight font-bold">{value}</div>
      {delta ? (
        <div className={cn('text-[12.5px]', hero ? 'text-primary-foreground' : TONE[deltaTone])}>
          {delta}
        </div>
      ) : null}
    </>
  )
  return onClick ? (
    <button type="button" onClick={onClick} className={classes}>
      {body}
    </button>
  ) : (
    <div className={classes}>{body}</div>
  )
}
