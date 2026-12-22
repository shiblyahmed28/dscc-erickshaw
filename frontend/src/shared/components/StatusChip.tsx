import { cn } from '@/shared/utils/cn'

export type ChipVariant = 'good' | 'warning' | 'critical' | 'neutral'

const VARIANT: Record<ChipVariant, string> = {
  good: 'bg-good/15 text-good',
  warning: 'bg-warn/15 text-[color-mix(in_srgb,var(--warn)_80%,black)]',
  critical: 'bg-bad/15 text-[color-mix(in_srgb,var(--bad)_80%,black)]',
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
