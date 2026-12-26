import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { Button } from '@/shared/components/ui/button'
import { formatDate, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type Consent, useConsents } from '../api/rideApi'

interface Props {
  vehicleId: string
  portal: 'citizen' | 'officer'
  canEnd: boolean
}

/** The drivers who may drive this e-rickshaw in the ride app (RD1.2), with Remove. Nothing is
 *  shown while there are none: most owners never use the app. */
export function ConsentList({ vehicleId, portal, canEnd }: Props) {
  const { t } = useTranslation('ride')
  const lang = useLang()
  const apiError = useApiError()
  const { list, end } = useConsents(vehicleId, portal)
  const [asking, setAsking] = useState<Consent | null>(null)
  if (list.isError)
    return <ErrorState message={t('consent.failed')} onRetry={() => void list.refetch()} />
  if (!list.data?.length) return null
  const name = (c: Consent) => pickLang({ ...c }, 'driver_name', lang)
  return (
    <section
      aria-label={t('consent.title')}
      className="grid gap-2 rounded-xl border border-line bg-surface p-3 text-sm"
    >
      <h3 className="m-0 text-sm font-semibold">{t('consent.title')}</h3>
      <ul className="m-0 grid list-none gap-2 p-0">
        {list.data.map((c) => (
          <li key={c.id} className="flex flex-wrap items-center gap-2">
            <span className="grid flex-1">
              <strong>{name(c)}</strong>
              <span className="text-muted">
                {t('consent.licence', { no: c.licence_no })} ·{' '}
                {c.valid_until
                  ? t('consent.until', { date: formatDate(c.valid_until, lang) })
                  : t('consent.always')}
              </span>
            </span>
            {canEnd ? (
              <Button
                variant="outline"
                className="min-h-11"
                aria-label={t('consent.removeOne', { name: name(c) })}
                onClick={() => setAsking(c)}
              >
                {t('consent.remove')}
              </Button>
            ) : null}
          </li>
        ))}
      </ul>
      {asking ? (
        <ConfirmDialog
          open
          destructive
          requireReason={portal === 'officer'}
          title={t('consent.removeOne', { name: name(asking) })}
          description={t('consent.removeBody')}
          confirmLabel={t('consent.remove')}
          onConfirm={(reason) => {
            end.mutate(
              { id: asking.id, reason },
              {
                onSuccess: () => toast.success(t('consent.removed')),
                onError: (e: unknown) => toast.error(apiError(e)),
              },
            )
            setAsking(null)
          }}
          onCancel={() => setAsking(null)}
        />
      ) : null}
    </section>
  )
}
