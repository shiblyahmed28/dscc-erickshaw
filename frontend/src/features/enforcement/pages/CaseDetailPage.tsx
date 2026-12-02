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
import { FileUpload } from '@/shared/files/FileUpload'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { shortHash } from '@/shared/files/validation'
import { formatDateTime, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type CaseAction,
  type CaseMove,
  type CasePerson,
  useCase,
  useCaseActions,
} from '../api/enforcementApi'
import { CASE_STATUS_VARIANT } from '../status'

const MOVES: CaseMove[] = ['settle', 'forward-to-court', 'withdraw']

/** One enforcement case: what was done, the fine, the evidence, and what can still be done. */
export default function CaseDetailPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useCase(id)
  const { move, attach, suspend } = useCaseActions(id)
  const [asking, setAsking] = useState<CaseMove | null>(null)
  const [suspending, setSuspending] = useState<CaseAction | null>(null)
  const [uploadKey, setUploadKey] = useState(0)

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const c = q.data
  const failed = (error: unknown) => toast.error(apiError(error))
  const openFile = (fileId: string) =>
    apiFetch<FileUrl>(`/core/files/${fileId}/url/`)
      .then(({ url }) => window.open(url, '_blank', 'noopener'))
      .catch(failed)

  const facts: [string, string][] = [
    [t('enforcement.offence'), lang === 'bn' ? c.offence.title_bn : c.offence.title_en],
    [
      t('enforcement.subject'),
      [t(`enforcement.subjects.${c.subject_type}`), c.subject_label?.[lang]]
        .filter(Boolean)
        .join(' · '),
    ],
    [t('enforcement.fine'), formatMoney(c.fine_amount, lang)],
    [t('enforcement.filed'), c.filed_at ? formatDateTime(c.filed_at, lang) : '—'],
    [
      t('enforcement.invoice'),
      c.invoice
        ? `${c.invoice.invoice_no} · ${t(`enforcement.invoiceStatus.${c.invoice.status}`, { defaultValue: c.invoice.status })}`
        : '—',
    ],
  ]
  const who = (person: CasePerson) =>
    `${lang === 'bn' ? person.name_bn : person.name_en || person.name_bn} · ${person.nid || '—'} · ${person.mobile || '—'}`
  if (c.payer)
    facts.push([
      c.payer_role
        ? `${t('enforcement.file.payer')} (${t(`enforcement.payerRole.${c.payer_role}`)})`
        : t('enforcement.file.payer'),
      who(c.payer),
    ])
  if (c.informed_owner) facts.push([t('enforcement.file.informed'), who(c.informed_owner)])
  if (c.identified_driver && c.identified_driver.id !== c.payer?.id)
    facts.push([t('enforcement.file.driver'), who(c.identified_driver)])
  if (c.place) facts.push([t('enforcement.place'), c.place])
  if (c.ward_number != null) facts.push([t('enforcement.ward'), formatNumber(c.ward_number, lang)])
  if (c.occurred_at) facts.push([t('enforcement.occurred'), formatDateTime(c.occurred_at, lang)])
  if (c.notes) facts.push([t('enforcement.notes'), c.notes])
  if (c.resolved_at) facts.push([t('enforcement.resolved'), formatDateTime(c.resolved_at, lang)])
  if (c.resolution_note) facts.push([t('enforcement.note'), c.resolution_note])

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader title={c.case_no} />
        <Button asChild variant="outline" className="min-h-11">
          <Link to="/enforcement">{t('enforcement.back')}</Link>
        </Button>
      </div>
      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <div>
          <StatusChip variant={CASE_STATUS_VARIANT[c.status]}>
            {t(`enforcement.statuses.${c.status}`)}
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
        {!c.is_closed ? (
          <div className="flex flex-wrap gap-2">
            <Can perm="case.manage">
              {MOVES.map((action) => (
                <Button
                  key={action}
                  variant={action === 'withdraw' ? 'destructive' : 'outline'}
                  className="min-h-11"
                  disabled={move.isPending}
                  onClick={() => setAsking(action)}
                >
                  {t(`enforcement.move.${action}`)}
                </Button>
              ))}
            </Can>
            <Can perm="registration.suspend_for_case">
              {c.actions.map((a) => (
                <Button
                  key={a.action}
                  variant="destructive"
                  className="min-h-11"
                  disabled={suspend.isPending}
                  onClick={() => setSuspending(a)}
                >
                  {lang === 'bn' ? a.label_bn : a.label_en}
                </Button>
              ))}
            </Can>
          </div>
        ) : null}
      </section>

      <section className="grid gap-2" aria-labelledby="evidence-title">
        <h2 id="evidence-title" className="m-0 text-base font-semibold">
          {t('enforcement.evidence')}
        </h2>
        {c.evidence.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('enforcement.noEvidence')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {c.evidence.map((e) => (
              <li
                key={e.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface p-3"
              >
                <span>
                  {e.file_name}
                  <span className="block text-xs text-muted">
                    {formatDateTime(e.captured_at, lang)} · {e.captured_by_name} ·{' '}
                    <code>{shortHash(e.sha256)}</code>
                  </span>
                </span>
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => void openFile(e.file_id)}
                >
                  {t('enforcement.open')}
                </Button>
              </li>
            ))}
          </ul>
        )}
        {!c.is_closed ? (
          <Can perm="violation.record">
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
        title={asking ? t(`enforcement.move.${asking}`) : ''}
        description={asking ? t(`enforcement.moveHelp.${asking}`) : ''}
        requireReason
        destructive={asking === 'withdraw'}
        onCancel={() => setAsking(null)}
        onConfirm={(note) => {
          if (asking) move.mutate({ action: asking, note }, { onError: failed })
          setAsking(null)
        }}
      />
      <ConfirmDialog
        open={suspending !== null}
        title={suspending ? (lang === 'bn' ? suspending.label_bn : suspending.label_en) : ''}
        description={t('enforcement.suspendHelp')}
        requireReason
        destructive
        onCancel={() => setSuspending(null)}
        onConfirm={(reason) => {
          if (suspending)
            suspend.mutate(
              { url: suspending.url, reason, caseId: suspending.case_id },
              {
                onSuccess: () => toast.success(t('enforcement.suspended')),
                onError: failed,
              },
            )
          setSuspending(null)
        }}
      />
    </div>
  )
}
