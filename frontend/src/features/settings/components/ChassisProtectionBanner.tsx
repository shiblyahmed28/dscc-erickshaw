import { TriangleAlert } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useAccess } from '@/shared/auth/useAccess'
import { useLang } from '@/shared/i18n/useLang'
import { useChassisPolicy } from '../api/chassisPolicyApi'

/** X16: a yellow banner while any chassis protection is off, for the people who work with chassis
 * (and the administrators of the setting). It lists what is off and links to the settings. */
export function ChassisProtectionBanner({ link = true }: { link?: boolean }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const access = useAccess()
  const allowed = access.hasAny('chassis.view', 'chassis.manage', 'settings.dscc.chassis')
  const policy = useChassisPolicy(allowed)
  const off = policy.data?.off ?? []
  if (!allowed || off.length === 0) return null
  return (
    <div
      role="status"
      data-testid="chassis-protection-banner"
      className="flex flex-wrap items-start gap-2 rounded-xl border border-warn bg-warn/10 p-3 text-sm"
    >
      <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-warn" />
      <div className="grid gap-0.5">
        <strong>{t('chassisProtection.banner')}</strong>
        <span className="text-muted">
          {off.map((o) => (lang === 'bn' ? o.bn : o.en)).join(' · ')}
        </span>
      </div>
      {link ? (
        <Link className="ms-auto underline" to="/settings">
          {t('chassisProtection.openSettings')}
        </Link>
      ) : null}
    </div>
  )
}
