import { cityLogoSrc, useCity } from '@/shared/city/city'
import { cn } from '@/shared/utils/cn'

/** The city corporation's emblem (the uploaded logo, else the bundled one). Decorative: the
 * organisation name always sits beside it. */
export function Logo({ className }: { className?: string }) {
  const city = useCity()
  return (
    <img
      src={cityLogoSrc(city)}
      alt=""
      width={96}
      height={96}
      className={cn('size-[42px] flex-none rounded-full bg-white object-contain', className)}
    />
  )
}
