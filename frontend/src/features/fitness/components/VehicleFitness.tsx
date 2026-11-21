import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Section } from '@/features/profiles/components/parts'
import { useAccess } from '@/shared/auth/useAccess'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCertificates } from '../api/fitnessApi'
import { CertificateActions } from './CertificateActions'
import { CertificateChip } from './CertificateChip'

/** Fitness section of the vehicle profile: the newest certificate (needs `page.fitness`). */
export function VehicleFitness({ vehicleId }: { vehicleId: string }) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const access = useAccess()
  const allowed = access.has('page.fitness')
  const q = useCertificates({ vehicle: vehicleId, enabled: allowed })
  if (!allowed)
    return (
      <Section title={t('profile.title')}>
        <p className="m-0 text-sm text-muted">— {t('profile.noAccess')}</p>
      </Section>
    )
  const cert = q.data?.results[0]
  return (
    <Section title={t('profile.title')}>
      {cert ? (
        <div className="grid gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold">{cert.cert_no}</span>
            <CertificateChip status={cert.status} />
            {cert.valid_until ? (
              <span className="text-xs text-muted">
                {t('cert.until', { date: formatDate(cert.valid_until, lang) })}
              </span>
            ) : null}
          </div>
          <CertificateActions cert={cert} />
          <Link to={`/fitness/inspections/${cert.inspection_id}`} className="text-sm">
            {t('profile.open')}
          </Link>
        </div>
      ) : (
        <p className="m-0 text-sm text-muted">{t('profile.none')}</p>
      )}
    </Section>
  )
}
