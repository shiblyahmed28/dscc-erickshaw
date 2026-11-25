import policeLogo from '@/assets/police-logo.webp'
import { useMe } from '@/shared/auth/useMe'
import { useLang } from '@/shared/i18n/useLang'

/**
 * Logos of the organisations that have their own branding (W1.3). The DSCC emblem is always shown by
 * ``Brand``; the logo of the signed-in user's organisation is shown beside it. An organisation
 * without a logo here shows its name only (an uploaded logo file arrives with W4.1).
 */
const LOGOS: Record<string, string> = { POLICE: policeLogo }

/** The user's organisation next to the DSCC brand: its logo and its header text, e.g.
 * "বাংলাদেশ পুলিশ (ট্রাফিক) / Bangladesh Police (Traffic)". Nothing for DSCC staff and citizens. */
export function OrgBrand() {
  const me = useMe()
  const lang = useLang()
  const org = me.data?.organisation
  if (!org || org.kind === 'DSCC' || org.kind === 'CITIZEN') return null
  const logo = LOGOS[org.kind]
  const text =
    lang === 'bn'
      ? org.header_text_bn || org.name_bn
      : org.header_text_en || org.name_en || org.header_text_bn
  return (
    <div
      className="flex items-center gap-2.5 border-t border-white/20 px-2 pt-3 pb-[18px]"
      data-testid="org-brand"
    >
      {logo ? (
        <img
          src={logo}
          alt=""
          width={96}
          height={96}
          className="size-[42px] flex-none rounded-full bg-white object-contain"
        />
      ) : null}
      <div className="font-bold leading-tight">{text}</div>
    </div>
  )
}
