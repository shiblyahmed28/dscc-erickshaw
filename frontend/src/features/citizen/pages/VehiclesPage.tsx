import { useState } from 'react'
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
import { toast } from 'sonner'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { RegistrationPlate } from '@/features/registration/components/RegistrationPlate'
import { StatusWordChip } from '@/features/registration/components/StatusWordChip'
import { formatDate } from '@/shared/i18n/format'
import { Button } from '@/shared/components/ui/button'
import { RequestDialog, type RequestKind } from '@/features/registration/components/RequestDialog'
import { useMyVehicles } from '../api/citizenApi'

/** The citizen's e-rickshaws with their plate, QR and Blue Book (dues arrive in P4). */
export default function VehiclesPage() {
  const { t } = useTranslation('citizen')
  const { t: tf } = useTranslation('fleet')
  const { t: tr } = useTranslation('registration')
  const lang = useLang()
  const apiError = useApiError()
  const q = useMyVehicles()
  const [requesting, setRequesting] = useState<{ id: string; kind: RequestKind } | null>(null)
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
              {v.registration ? (
                <div className="mt-2 grid gap-2">
                  <RegistrationPlate
                    plateBn={v.registration.plate_no_bn}
                    plateEn={v.registration.plate_no_en}
                    colour={v.colour_hex ?? '#444444'}
                    qr={v.registration.qr_svg}
                  />
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <StatusWordChip status={v.registration.status_word} />
                    <span dir="ltr">{v.registration.registration_no}</span>
                    <span className="text-muted">
                      {tr('validUntil')}: {formatDate(v.registration.valid_until, lang)}
                    </span>
                  </div>
                  <p className="m-0 text-xs text-muted">{tr('citizen.qrHelp')}</p>
                  <div className="flex flex-wrap gap-2">
                    {v.registration.has_blue_book ? (
                      <Button
                        variant="outline"
                        className="min-h-11"
                        onClick={() =>
                          void openPdf(`/citizen/vehicles/${v.id}/blue-book/`).catch((e: unknown) =>
                            toast.error(apiError(e)),
                          )
                        }
                      >
                        {tr('citizen.blueBook')}
                      </Button>
                    ) : null}
                    {(
                      ['DUPLICATE_PLATE', 'DUPLICATE_BLUE_BOOK', 'TRANSFER', 'CANCEL'] as const
                    ).map((kind) => (
                      <Button
                        key={kind}
                        variant="outline"
                        className="min-h-11"
                        onClick={() => setRequesting({ id: v.id, kind })}
                      >
                        {tr(`request.button.${kind}`)}
                      </Button>
                    ))}
                    {v.registration.has_plate ? (
                      <Button
                        variant="outline"
                        className="min-h-11"
                        onClick={() =>
                          void openPdf(`/citizen/vehicles/${v.id}/plate/`).catch((e: unknown) =>
                            toast.error(apiError(e)),
                          )
                        }
                      >
                        {tr('citizen.plateFile')}
                      </Button>
                    ) : null}
                    {v.registration.has_card ? (
                      <Button
                        variant="outline"
                        className="min-h-11"
                        onClick={() =>
                          void openPdf(`/citizen/vehicles/${v.id}/card/`).catch((e: unknown) =>
                            toast.error(apiError(e)),
                          )
                        }
                      >
                        {tr('citizen.cardFile')}
                      </Button>
                    ) : null}
                  </div>
                </div>
              ) : (
                <p className="m-0 text-xs text-muted">{t('vehicles.notRegistered')}</p>
              )}
            </li>
          ))}
        </ul>
      )}
      {requesting ? (
        <RequestDialog
          kind={requesting.kind}
          citizen
          endpoint={`/citizen/vehicles/${requesting.id}/requests/`}
          onClose={() => setRequesting(null)}
        />
      ) : null}
    </div>
  )
}
