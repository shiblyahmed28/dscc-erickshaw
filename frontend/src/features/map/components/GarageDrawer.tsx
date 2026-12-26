import { useTranslation } from 'react-i18next'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/shared/components/ui/sheet'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useGarageVehicles } from '../api/mapApi'

/** The vehicles of a garage (only those the user may see), opened from a garage marker. */
export function GarageDrawer({ id, onClose }: { id: string | null; onClose: () => void }) {
  const { t } = useTranslation('map')
  const lang = useLang()
  const apiError = useApiError()
  const q = useGarageVehicles(id)
  const g = q.data?.garage
  const rows = q.data?.vehicles ?? []
  return (
    <Sheet open={id !== null} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle>
            {g
              ? `${g.garage_no} · ${lang === 'bn' ? g.name_bn : g.name_en || g.name_bn}`
              : t('garage.title')}
          </SheetTitle>
          <SheetDescription>
            {g
              ? t('garage.summary', {
                  capacity: formatNumber(g.capacity, lang),
                  count: formatNumber(rows.length, lang),
                })
              : ''}
          </SheetDescription>
        </SheetHeader>
        <div className="grid gap-2 px-4 pb-6">
          {q.isLoading ? (
            <LoadingState />
          ) : q.isError ? (
            <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
          ) : rows.length === 0 ? (
            <EmptyState title={t('garage.empty')} />
          ) : (
            <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('garage.vehicles')}>
              {rows.map((v) => (
                <li
                  key={v.vehicle_id}
                  className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2 text-sm"
                >
                  <RecordLink to={`/vehicles/${v.vehicle_id}`} className="min-h-6 font-semibold">
                    {lang === 'bn' ? v.plate_no_bn : v.plate_no_en}
                  </RecordLink>
                  <StatusChip variant={v.registration_status === 'ACTIVE' ? 'good' : 'warning'}>
                    {t(`status.${v.registration_status || 'NONE'}`, v.registration_status)}
                  </StatusChip>
                  <span className="text-muted">
                    {lang === 'bn' ? v.owner_name_bn : v.owner_name_en || v.owner_name_bn}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
