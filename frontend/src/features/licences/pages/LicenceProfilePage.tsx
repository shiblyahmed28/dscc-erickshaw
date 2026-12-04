import { EnforcementHistory } from '@/features/enforcement/components/EnforcementHistory'
import { FileCaseButton } from '@/features/enforcement/components/FileCaseButton'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { formatDate, formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type LicenceAction, openLicencePdf, useLicence, useLicenceAction } from '../api/licenceApi'
import { LICENCE_STATUS_VARIANT } from '../status'

/** Which action the licence's status allows (the API checks it again). */
const ALLOWED: Record<LicenceAction, string[]> = {
  suspend: ['ACTIVE'],
  reinstate: ['SUSPENDED'],
  cancel: ['ACTIVE', 'SUSPENDED', 'EXPIRED'],
}
const PERMISSION: Record<LicenceAction, string> = {
  suspend: 'licence.suspend',
  reinstate: 'licence.reinstate',
  cancel: 'licence.cancel',
}

/** One licence (X3.1): details, holder, QR, PDF, history, and suspend / reinstate / cancel. */
export default function LicenceProfilePage() {
  const { t } = useTranslation('licences')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useLicence(id)
  const act = useLicenceAction(id)
  const [asking, setAsking] = useState<LicenceAction | null>(null)

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const l = q.data
  const pick = (v: { bn: string; en: string } | null | undefined) =>
    v ? (lang === 'bn' ? v.bn : v.en || v.bn) : ''
  const failed = (error: unknown) => toast.error(apiError(error))
  const openFile = (fileId: string) =>
    apiFetch<FileUrl>(`/core/files/${fileId}/url/`)
      .then(({ url }) => window.open(url, '_blank', 'noopener'))
      .catch(failed)

  const facts: [string, string][] = [
    [t('col.kind'), t(`kinds.${l.kind}`)],
    [t('col.holder'), pick(l.holder)],
  ]
  if (pick(l.subject)) facts.push([t('col.subject'), pick(l.subject)])
  if (l.ward_name) facts.push([t('col.ward'), pick(l.ward_name)])
  facts.push([t('field.validFrom'), formatDate(l.valid_from, lang)])
  facts.push([
    t('field.validUntil'),
    l.valid_until ? formatDate(l.valid_until, lang) : t('field.followsCompany'),
  ])
  if (l.issued_at) facts.push([t('field.issuedAt'), formatDateTime(l.issued_at, lang)])
  if (l.issued_by_name) facts.push([t('field.issuedBy'), l.issued_by_name])
  if (l.quota_total != null)
    facts.push([
      t('field.quota'),
      t('field.quotaValue', {
        used: formatNumber(l.quota_used ?? 0, lang),
        total: formatNumber(l.quota_total, lang),
      }),
    ])
  if (l.parent_no) facts.push([t('field.parent'), l.parent_no])
  if (l.source_application_no) facts.push([t('field.application'), l.source_application_no])
  facts.push([t('field.valid'), l.valid_now ? t('field.yes') : t('field.no')])
  if (l.status_reason) facts.push([t('field.reason'), l.status_reason])

  const actions = (Object.keys(ALLOWED) as LicenceAction[]).filter((a) =>
    ALLOWED[a].includes(l.status),
  )

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader title={l.licence_no} />
        <div className="flex flex-wrap gap-2">
          {l.kind === 'DRIVING' ? <FileCaseButton subject="DRIVING_LICENCE" id={l.id} /> : null}
          <Can perm="page.licences">
            <Button asChild variant="outline" className="min-h-11">
              <Link to="/licences">{t('back')}</Link>
            </Button>
          </Can>
        </div>
      </div>

      <section className="grid gap-4 rounded-xl border border-line bg-surface p-4 md:grid-cols-[1fr_auto]">
        <div className="grid content-start gap-3">
          <div>
            <StatusChip variant={LICENCE_STATUS_VARIANT[l.status]}>
              {t(`statuses.${l.status}`)}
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
          <div className="flex flex-wrap gap-2">
            <Can perm="page.licences">
              <Button
                variant="outline"
                className="min-h-11"
                onClick={() =>
                  void openLicencePdf(`/licensing/licences/${l.id}/pdf/`).catch(failed)
                }
              >
                {t('pdf')}
              </Button>
            </Can>
            {actions.map((a) => (
              <Can key={a} perm={PERMISSION[a]}>
                <Button
                  variant={a === 'reinstate' ? 'outline' : 'destructive'}
                  className="min-h-11"
                  disabled={act.isPending}
                  onClick={() => setAsking(a)}
                >
                  {t(`action.${a}`)}
                </Button>
              </Can>
            ))}
          </div>
        </div>
        {l.qr ? (
          <figure className="m-0 grid justify-items-center gap-1">
            <img src={l.qr} alt={t('qr')} className="h-36 w-36" />
            <figcaption className="max-w-40 text-center text-xs text-muted">
              {t('qrHelp')}
            </figcaption>
          </figure>
        ) : null}
      </section>

      {l.person ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <h2 className="m-0 text-base font-semibold">{t('field.person')}</h2>
          <dl className="m-0 grid gap-3 sm:grid-cols-2">
            <div>
              <dt className="text-xs text-muted">{t('col.holder')}</dt>
              <dd className="m-0">
                {lang === 'bn' ? l.person.name_bn : l.person.name_en || l.person.name_bn}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('field.nid')}</dt>
              <dd className="m-0 font-mono">{l.person.nid || '—'}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('field.mobile')}</dt>
              <dd className="m-0">{l.person.mobile || '—'}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('field.email')}</dt>
              <dd className="m-0">{l.person.email || '—'}</dd>
            </div>
          </dl>
        </section>
      ) : null}

      {l.learner_permit ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <h2 className="m-0 text-base font-semibold">{t('permit.title')}</h2>
          <dl className="m-0 grid gap-3 sm:grid-cols-2">
            <div>
              <dt className="text-xs text-muted">{t('permit.number')}</dt>
              <dd className="m-0">{l.learner_permit.licence_no}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('col.status')}</dt>
              <dd className="m-0">
                <StatusChip variant={LICENCE_STATUS_VARIANT[l.learner_permit.status]}>
                  {t(`statuses.${l.learner_permit.status}`)}
                </StatusChip>
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('permit.validUntil')}</dt>
              <dd className="m-0">
                {l.learner_permit.valid_until
                  ? formatDate(l.learner_permit.valid_until, lang)
                  : '—'}
              </dd>
            </div>
          </dl>
          {l.learner_permit.status === 'CLOSED' ? (
            <p className="m-0 text-sm text-muted">{t('permit.closedBy')}</p>
          ) : null}
        </section>
      ) : null}

      {l.kind === 'DRIVING' || l.kind === 'LEARNER' ? (
        <EnforcementHistory subject={{ licence: l.id }} />
      ) : null}

      <section className="grid gap-2" aria-labelledby="licence-documents">
        <h2 id="licence-documents" className="m-0 text-base font-semibold">
          {t('documents.title')}
        </h2>
        {(l.documents ?? []).length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('documents.none')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {(l.documents ?? []).map((d) => (
              <li
                key={d.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface p-3"
              >
                <span>
                  {ta(`docType.${d.doc_type}`, { defaultValue: d.doc_type })} · {d.file_name}
                  <span className="block text-xs text-muted">
                    {d.application_no} · {t(`apps.docStatus.${d.status}`)}
                  </span>
                </span>
                <Button
                  variant="outline"
                  className="min-h-11"
                  aria-label={t('documents.open', { name: d.file_name })}
                  onClick={() => void openFile(d.file_id)}
                >
                  {t('documents.view')}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="grid gap-2" aria-labelledby="licence-history">
        <h2 id="licence-history" className="m-0 text-base font-semibold">
          {t('history')}
        </h2>
        {l.events.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('noHistory')}</p>
        ) : (
          <ol className="m-0 grid list-none gap-2 p-0">
            {l.events.map((e) => (
              <li key={e.id} className="rounded-xl border border-line bg-surface p-3">
                <span className="font-semibold">{t(`events.${e.type}`)}</span>
                <span className="block text-xs text-muted">
                  {e.at ? formatDateTime(e.at, lang) : ''}
                  {e.actor_name ? ` · ${e.actor_name}` : ''}
                </span>
                {e.reason ? <span className="block text-sm">{e.reason}</span> : null}
              </li>
            ))}
          </ol>
        )}
      </section>

      <ConfirmDialog
        open={asking !== null}
        title={asking ? t(`action.${asking}`) : ''}
        description={asking ? t(`actionHelp.${asking}`) : ''}
        requireReason
        destructive={asking !== 'reinstate'}
        onCancel={() => setAsking(null)}
        onConfirm={(reason) => {
          if (asking) {
            const done = asking
            act.mutate(
              { action: done, reason },
              { onSuccess: () => toast.success(t(`done.${done}`)), onError: failed },
            )
          }
          setAsking(null)
        }}
      />
    </div>
  )
}
