import { useTranslation } from 'react-i18next'
import { STATE_VARIANT, stateLabelKey, type ApplicationState } from '@/features/applications/states'
import { StatusChip } from '@/shared/components/StatusChip'

/** Status in words (colour is never the only signal). */
export function StateChip({ state, submittedAt }: { state: string; submittedAt?: string | null }) {
  const { t } = useTranslation('applications')
  return (
    <StatusChip variant={STATE_VARIANT[state as ApplicationState] ?? 'neutral'}>
      {t(stateLabelKey({ state, submitted_at: submittedAt ?? null }))}
    </StatusChip>
  )
}
