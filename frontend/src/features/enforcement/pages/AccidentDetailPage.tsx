import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { RecordLink } from '@/shared/auth/RecordLink'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { formatDate, formatDateTime, formatNumber, formatClock } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type AccidentStatus, useAccident, useAccidentActions } from '../api/accidentApi'
import type { CasePerson } from '../api/enforcementApi'
import { ACCIDENT_STATUS_VARIANT } from '../status'

/** One accident: where and when, the vehicles and people, photos, and its next status. */
export default function AccidentDetailPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useAccident(id)
  const { move, attach } = useAccidentActions(id)
  const [asking, setAsking] = useState<AccidentStatus | null>(null)
  const [uploadKey, setUploadKey] = useState(0)

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const a = q.data
  const failed = (error: unknown) => toast.error(apiError(error))
  const openFile = (fileId: string) =>
    apiFetch<FileUrl>(`/core/files/${fileId}/url/`)
      .then(({ url }) => window.open(url, '_blank', 'noopener'))
      .catch(failed)
  const who = (p: CasePerson) =>
    `${lang === 'bn' ? p.name_bn : p.name_en || p.name_bn} · ${p.nid || '—'} · ${p.mobile || '—'}`

  const facts: [string, string][] = [
    [t('enforcement.accident.date'), formatDate(a.accident_date, lang)],
    [t('enforcement.place'), lang === 'bn' ? a.location_bn : a.location_en],
  ]
  if (a.accident_time)
    facts.push([t('enforcement.accident.time'), formatClock(a.accident_time, lang)])
  if (a.ward_number != null) facts.push([t('enforcement.ward'), formatNumber(a.ward_number, lang)])
  if (a.police_station) facts.push([t('enforcement.accident.station'), a.police_station])
  const description =
    lang === 'bn' ? a.description_bn || a.description_en : a.description_en || a.description_bn
  if (description) facts.push([t('enforcement.accident.description'), description])
  facts.push([
    t('enforcement.accident.reported'),
    `${formatDateTime(a.reported_at, lang)} · ${a.reported_by_name}`,
  ])
  if (a.resolved_at)
    facts.push([
      t('enforcement.resolved'),
      `${formatDateTime(a.resolved_at, lang)} · ${a.resolved_by_name}`,
    ])
  if (a.resolution_note) facts.push([t('enforcement.note'), a.resolution_note])

  return (
    <div className="grid gap-4">
      <PageHeader
        title={a.accident_no}
        actions={
          <Button asChild variant="outline" className="min-h-11">
            <Link to="/enforcement/accidents">{t('enforcement.accident.back')}</Link>
          </Button>
        }
      />
      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <div>
          <StatusChip variant={ACCIDENT_STATUS_VARIANT[a.status]}>
            {t(`enforcement.accident.statuses.${a.status}`)}
          </StatusChip>
        </div>
        <dl className="m-0 grid gap-3 sm:grid-cols-2">
          {facts.map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs text-muted">{label}</dt>
              <dd className="m-0">{value}</dd>
            </div>
          ))}
        </dl>
        {a.moves.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {a.moves.map((to) => (
              <Button
                key={to}
                variant="outline"
                className="min-h-11"
                disabled={move.isPending}
                onClick={() => setAsking(to)}
              >
                {t(`enforcement.accident.move.${to}`)}
              </Button>
            ))}
          </div>
        ) : null}
      </section>

      <section className="grid gap-2" aria-labelledby="accident-vehicles">
        <h2 id="accident-vehicles" className="m-0 text-base font-semibold">
          {t('enforcement.accident.vehicles')}
        </h2>
        {a.vehicles.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('enforcement.accident.noVehicle')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {a.vehicles.map((v) => (
              <li key={v.id} className="rounded-xl border border-line bg-surface p-3 text-sm">
                {v.vehicle_id ? (
                  <RecordLink
                    to={`/vehicles/${v.vehicle_id}`}
                    className="min-h-11 content-center font-semibold underline"
                  >
                    {v.label[lang]}
                  </RecordLink>
                ) : (
                  <strong>{v.description}</strong>
                )}
                {v.owner ? (
                  <span className="block">
                    {t('enforcement.accident.owner')}: {who(v.owner)}
                  </span>
                ) : null}
                {v.driver ? (
                  <span className="block">
                    {t('enforcement.accident.driver')}: {who(v.driver)}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>

      {a.people.length > 0 ? (
        <section className="grid gap-2" aria-labelledby="accident-people">
          <h2 id="accident-people" className="m-0 text-base font-semibold">
            {t('enforcement.accident.people')}
          </h2>
          <ul className="m-0 grid list-none gap-2 p-0">
            {a.people.map((p) => (
              <li key={p.id} className="rounded-xl border border-line bg-surface p-3 text-sm">
                <strong>{lang === 'bn' ? p.name_bn : p.name_en || p.name_bn}</strong> ·{' '}
                {t(`enforcement.accident.roles.${p.role}`)} ·{' '}
                {t(`enforcement.accident.injuries.${p.injury}`)}
                {p.mobile ? ` · ${p.mobile}` : ''}
                {p.nid ? ` · ${p.nid}` : ''}
                {p.note ? <span className="block text-muted">{p.note}</span> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="grid gap-2" aria-labelledby="accident-photos">
        <h2 id="accident-photos" className="m-0 text-base font-semibold">
          {t('enforcement.file.photos')}
        </h2>
        {a.files.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('enforcement.noEvidence')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {a.files.map((f) => (
              <li
                key={f.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface p-3 text-sm"
              >
                <span>{f.file_name}</span>
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => void openFile(f.file_id)}
                >
                  {t('enforcement.open')}
                </Button>
              </li>
            ))}
          </ul>
        )}
        {!a.is_closed ? (
          <Can perm="accident.record">
            <FileUpload
              key={uploadKey}
              purpose="EVIDENCE"
              disabled={attach.isPending}
              onUploaded={(file) =>
                attach.mutate(file.id, {
                  onSuccess: () => {
                    toast.success(t('enforcement.evidenceAdded'))
                    setUploadKey((k) => k + 1)
                  },
                  onError: failed,
                })
              }
            />
          </Can>
        ) : null}
      </section>

      <ConfirmDialog
        open={asking !== null}
        title={asking ? t(`enforcement.accident.move.${asking}`) : ''}
        description={t('enforcement.accident.moveHelp')}
        requireReason
        onCancel={() => setAsking(null)}
        onConfirm={(note) => {
          if (asking) move.mutate({ status: asking, note }, { onError: failed })
          setAsking(null)
        }}
      />
    </div>
  )
}
