import { useTranslation } from 'react-i18next'
import { Section } from '@/features/profiles/components/parts'
import { useRegistrations } from '../api/registrationApi'
import { RegistrationCard } from './RegistrationCard'
import { StatusHistory } from './StatusHistory'

/** Registration section of the vehicle profile (the newest registration of the vehicle). */
export function VehicleRegistration({ vehicleId }: { vehicleId: string }) {
  const { t } = useTranslation('registration')
  const q = useRegistrations({ vehicle: vehicleId })
  const reg = q.data?.results[0]
  return (
    <Section title={t('title')}>
      {reg ? (
        <div className="grid gap-3">
          <RegistrationCard reg={reg} />
          <StatusHistory registrationId={reg.id} />
        </div>
      ) : (
        <p className="m-0 text-sm text-muted">— {t('none')}</p>
      )}
    </Section>
  )
}
