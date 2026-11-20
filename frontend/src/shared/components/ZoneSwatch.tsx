import { cn } from '@/shared/utils/cn'

interface Props {
  /** Zone colour from the API (geo_op_zone.colour_hex); identical in every theme. */
  colour: string
  /** Short code shown inside, e.g. the area letter. */
  code: string
  className?: string
}

export function ZoneSwatch({ colour, code, className }: Props) {
  return (
    <span
      className={cn(
        'inline-grid size-[30px] place-items-center rounded-[7px] font-bold text-white',
        className,
      )}
      style={{ backgroundColor: colour }}
    >
      {code}
    </span>
  )
}
