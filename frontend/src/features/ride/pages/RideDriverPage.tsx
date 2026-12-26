import { type ReactNode, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatDateTime, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type DriverAction,
  type DriverStatus,
  type RideDriverDetail,
  useDriverActions,
  useRideDriver,
} from '../api/rideApi'

const CHIP = {
  PENDING: 'warning',
  APPROVED: 'good',
  SUSPENDED: 'critical',
  REFUSED: 'neutral',
} as const
/** What an officer may do in each state (the server decides; this only hides dead buttons). */
const ACTIONS: Record<DriverStatus, DriverAction[]> = {
  PENDING: ['approve', 'refuse'],
  APPROVED: ['suspend'],
  SUSPENDED: ['reinstate'],
  REFUSED: ['approve'],
}
type Asking = { what: DriverAction } | { what: 'unlink'; link: string; plate: string }

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{name}</dt>
      <dd className="m-0">{children}</dd>
    </div>
  )
}

/** One driver of the ride app: the licence, the e-rickshaws with the owner's consent, the
 *  decision (RD1.2). Every action asks for a reason. */
export default function RideDriverPage() {
  const { id = '' } = useParams()
  const { t } = useTranslation('ride')
  const lang = useLang()
  const apiError = useApiError()
  const q = useRideDriver(id)
  const { decide, unlink } = useDriverActions(id)
  const [asking, setAsking] = useState<Asking | null>(null)
  if (q.isPending) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const d: RideDriverDetail = q.data
  const status = d.status as DriverStatus

  const confirm = (reason: string) => {
    if (!asking) return
    const done = {
      onSuccess: () => toast.success(t(`drivers.done.${asking.what}`)),
      onError: (e: unknown) => toast.error(apiError(e)),
    }
    if (asking.what === 'unlink') unlink.mutate({ link_id: asking.link, reason }, done)
    else decide.mutate({ action: asking.what, reason }, done)
    setAsking(null)
  }

  return (
    <div className="grid gap-4">
      <PageHeader title={pickLang({ ...d }, 'name', lang)} subtitle={t('drivers.one')} />
      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center gap-2">
          <StatusChip variant={CHIP[status]}>{t(`drivers.states.${status}`)}</StatusChip>
          {d.reason ? <span className="text-sm">{d.reason}</span> : null}
          <Can perm="ride.manage_drivers">
            <span className="ms-auto flex flex-wrap gap-2">
              {ACTIONS[status].map((what) => (
                <Button
                  key={what}
                  className="min-h-11"
                  variant={what === 'approve' || what === 'reinstate' ? 'default' : 'outline'}
                  onClick={() => setAsking({ what })}
                >
                  {t(`drivers.do.${what}`)}
                </Button>
              ))}
            </span>
          </Can>
        </div>
        <dl className="m-0 grid gap-3 sm:grid-cols-3">
          <Fact name={t('drivers.licence')}>
            <span dir="ltr">{d.licence_no}</span>
          </Fact>
          <Fact name={t('drivers.licenceState')}>
            {t(`drivers.licenceStates.${d.licence_status}`)}
          </Fact>
          <Fact name={t('drivers.licenceUntil')}>
            {d.licence_valid_until ? formatDate(d.licence_valid_until, lang) : '—'}
          </Fact>
          <Fact name={t('riders.mobile')}>
            <span dir="ltr">{d.mobile ?? '—'}</span>
          </Fact>
          <Fact name={t('drivers.asked')}>{formatDateTime(d.created_at, lang)}</Fact>
          <Fact name={t('drivers.decided')}>
            {d.decided_at
              ? `${formatDateTime(d.decided_at, lang)} · ${d.decided_by_name || t('drivers.byRule')}`
              : '—'}
          </Fact>
        </dl>
      </section>
      <section
        aria-label={t('drivers.vehicles')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      >
        <h2 className="m-0 text-base font-semibold">{t('drivers.vehicles')}</h2>
        {d.links.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('drivers.noVehicles')}</p>
        ) : null}
        {d.links.map((l) => {
          const plate = pickLang({ ...l }, 'plate_no', lang)
          return (
            <div
              key={l.id}
              className="grid gap-1 border-t border-line pt-2 text-sm first:border-0 sm:grid-cols-[1fr_auto]"
            >
              <div className="grid gap-1">
                <span className="flex flex-wrap items-center gap-2">
                  <strong>{plate}</strong>
                  <span dir="ltr">{l.registration_no}</span>
                  <StatusChip variant={l.usable ? 'good' : 'neutral'}>
                    {t(l.usable ? 'drivers.usable' : 'drivers.notUsable')}
                  </StatusChip>
                </span>
                <span className="text-muted">
                  {t('drivers.owner', { name: pickLang({ ...l }, 'owner_name', lang) })} ·{' '}
                  {t(`consent.method.${l.method}`)} ·{' '}
                  {l.valid_until
                    ? t('consent.until', { date: formatDate(l.valid_until, lang) })
                    : t('consent.always')}
                </span>
                {l.revoked_at ? (
                  <span className="text-muted">
                    {t('drivers.ended', { date: formatDateTime(l.revoked_at, lang) })}
                    {l.revoke_reason ? ` · ${l.revoke_reason}` : ''}
                  </span>
                ) : (
                  l.problems.map((p) => (
                    <span key={p.code} className="text-bad">
                      {pickLang({ ...p }, 'message', lang)}
                    </span>
                  ))
                )}
              </div>
              {l.revoked_at ? null : (
                <Can perm="ride.manage_drivers">
                  <Button
                    variant="outline"
                    className="min-h-11"
                    onClick={() => setAsking({ what: 'unlink', link: l.id, plate })}
                  >
                    {t('drivers.do.unlink')}
                  </Button>
                </Can>
              )}
            </div>
          )
        })}
      </section>
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          title={
            asking.what === 'unlink'
              ? t('drivers.unlinkTitle', { plate: asking.plate })
              : t(`drivers.do.${asking.what}`)
          }
          description={t('drivers.reasonHelp')}
          confirmLabel={t(`drivers.do.${asking.what}`)}
          destructive={['refuse', 'suspend', 'unlink'].includes(asking.what)}
          onConfirm={confirm}
          onCancel={() => setAsking(null)}
        />
      ) : null}
    </div>
  )
}
