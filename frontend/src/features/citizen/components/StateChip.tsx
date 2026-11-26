import { useTranslation } from 'react-i18next'
import { STATE_VARIANT, type ApplicationState } from '@/features/applications/states'
import { StatusChip } from '@/shared/components/StatusChip'

/** Status in words (colour is never the only signal). */
export function StateChip({ state }: { state: string }) {
  const { t } = useTranslation('applications')
  return (
    <StatusChip variant={STATE_VARIANT[state as ApplicationState] ?? 'neutral'}>
      {t(`state.${state}`)}
    </StatusChip>
  )
}
