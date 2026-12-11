import { formatPlate, type PlateParts } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

interface Props extends PlateParts {
  /** Zone colour from the API; white letters on this colour (Schedule III). */
  colour: string
  className?: string
}

export function PlateBadge({ colour, className, ...plate }: Props) {
  const lang = useLang()
  return (
    <span
      data-slot="plate"
      className={cn(
        'inline-block rounded-[5px] px-2 py-px text-[12.5px] font-semibold whitespace-nowrap text-white',
        className,
      )}
      style={{ backgroundColor: colour }}
    >
      {formatPlate(plate, lang)}
    </span>
  )
}
