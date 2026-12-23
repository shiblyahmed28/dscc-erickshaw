import { cn } from '@/shared/utils/cn'

export type ChipVariant = 'good' | 'warning' | 'critical' | 'neutral'

// text-good, text-warn and text-bad are the readable text forms of the colours (tokens.css, B-030)
const VARIANT: Record<ChipVariant, string> = {
  good: 'bg-good/15 text-good',
  warning: 'bg-warn/15 text-warn',
  critical: 'bg-bad/15 text-bad',
  neutral: 'bg-soft text-muted',
}

interface Props {
  variant: ChipVariant
  /** Colour is never the only signal: the text is mandatory. */
  children: string
  className?: string
}

export function StatusChip({ variant, children, className }: Props) {
  return (
    <span
      data-slot="status-chip"
      data-variant={variant}
      className={cn(
        'inline-block rounded-full px-2.5 py-px text-xs font-semibold whitespace-nowrap',
        VARIANT[variant],
        className,
      )}
    >
      {children}
    </span>
  )
}
