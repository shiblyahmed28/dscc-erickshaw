import logo from '@/assets/dscc-logo.png'
import { cn } from '@/shared/utils/cn'

/** The DSCC emblem (docs/dscc.png). Decorative: the organisation name always sits beside it. */
export function Logo({ className }: { className?: string }) {
  return (
    <img
      src={logo}
      alt=""
      width={96}
      height={96}
      className={cn('size-[42px] flex-none rounded-full bg-white object-contain', className)}
    />
  )
}
