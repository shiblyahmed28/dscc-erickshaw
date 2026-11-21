import { useTranslation } from 'react-i18next'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useMyVehicles } from '../api/citizenApi'

/** The citizen's e-rickshaws (plate, QR and dues arrive with registration in P3.4 and P4). */
export default function VehiclesPage() {
  const { t } = useTranslation('citizen')
  const { t: tf } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const q = useMyVehicles()
  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const rows = q.data ?? []
  return (
    <div className="grid gap-4">
      <PageHeader title={t('vehicles.title')} />
      {rows.length === 0 ? (
        <EmptyState title={t('vehicles.empty')} description={t('vehicles.emptyHelp')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('vehicles.title')}>
          {rows.map((v) => (
            <li key={v.id} className="grid gap-1 rounded-xl border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center gap-2">
                {v.colour_hex && v.op_zone_code ? (
                  <ZoneSwatch colour={v.colour_hex} code={v.op_zone_code} />
                ) : null}
                <strong dir="ltr">{v.chassis_no}</strong>
                <StatusChip variant="neutral">{tf(`vehicles.status.${v.status}`)}</StatusChip>
              </div>
              <p className="m-0 text-sm text-muted">
                {v.model_name} · {formatNumber(v.passenger_capacity, lang)} {t('vehicles.seats')}
              </p>
              <p className="m-0 text-xs text-muted">{t('vehicles.notRegistered')}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
