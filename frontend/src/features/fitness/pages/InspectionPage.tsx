import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { Input } from '@/shared/components/ui/input'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { useWorkflowProgress } from '@/features/approvals/api/approvalApi'
import { FeePanel } from '@/features/finance/components/FeePanel'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  certificatePdf,
  defectNoticePdf,
  useCompleteInspection,
  useInspection,
  useReinspect,
  useSaveResults,
} from '../api/fitnessApi'
import { CertificateChip, ResultChip } from '../components/CertificateChip'
import { InspectionContextPanel } from '../components/InspectionContextPanel'
import { ChipCheckPanel } from '../components/ChipCheckPanel'
import { needsVerification, verificationDone } from '../lib/verification'
import { SignOff } from '../components/SignOff'
import { itemState, previewResult, type Entry } from '../lib/evaluate'
import type { Inspection, InspectionItem, ResultInput } from '../types'

interface Row extends Entry {
  remarks: string
  photo: string | null
  text: string
}

function initial(item: InspectionItem): Row {
  return {
    passed: item.passed,
    measured: item.measured_value,
    remarks: item.remarks,
    photo: item.photo_file_id,
    text: item.measured_value === null ? '' : String(item.measured_value),
  }
}

/** `/fitness/inspections/:id`: the checklist form (touch friendly) or, once completed, the outcome. */
export default function InspectionPage() {
  const apiError = useApiError()
  const { id } = useParams()
  const q = useInspection(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  return <InspectionForm key={q.data.id} data={q.data} />
}

function InspectionForm({ data }: { data: Inspection }) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const save = useSaveResults(data.id)
  const complete = useCompleteInspection(data.id)
  const reinspect = useReinspect()
  const [rows, setRows] = useState<Record<string, Row>>(() =>
    Object.fromEntries(data.items.map((i) => [i.code, initial(i)])),
  )
  // X5.4: a part that does not match fails the inspection; a pass needs every part answered
  const parts = data.serial_checks ?? []
  const partDiffers = parts.some((p) => p.matches === false)
  const partsOpen = data.completed_at === null && parts.some((p) => p.matches === null)
  // X13.2: a chassis chip that failed fails the inspection; one not yet tapped blocks a pass
  const chipFailed = data.chip_check?.result?.outcome === 'FAIL'
  const chipOpen =
    data.completed_at === null && !!data.chip_check?.required && !data.chip_check.result
  const items = useMemo(() => previewResult(data.items, rows), [data, rows])
  const preview = partDiffers || chipFailed ? { ...items, result: 'FAIL' as const } : items
  const partsUnanswered = partsOpen && preview.result !== 'FAIL'
  const chipUntapped = chipOpen && preview.result !== 'FAIL'

  const open = data.completed_at === null
  const name = (o: { name_bn: string; name_en: string }) =>
    lang === 'bn' ? o.name_bn : o.name_en || o.name_bn
  const criteria = (o: InspectionItem) =>
    lang === 'bn' ? o.criteria_bn : o.criteria_en || o.criteria_bn
  const set = (code: string, patch: Partial<Row>) =>
    setRows((r) => ({ ...r, [code]: { ...(r[code] as Row), ...patch } }))
  const body = (): ResultInput[] =>
    data.items.map((i) => {
      const r = rows[i.code] ?? initial(i)
      return {
        item: i.code,
        passed: r.passed,
        measured_value: r.measured,
        remarks: r.remarks,
        photo_file: r.photo,
      }
    })
  // an entry the server would refuse (a measured item with no value) is not sent as a draft
  const sendable = () => body().filter((b) => b.passed !== null || b.measured_value !== null)
  const run = (finish: boolean) => {
    const rowsToSend = finish ? body() : sendable()
    save
      .mutateAsync(rowsToSend)
      .then(() => (finish ? complete.mutateAsync() : null))
      .then((done) => {
        toast.success(
          finish ? t(`done.${done?.result === 'PASS' ? 'pass' : 'fail'}`) : t('done.saved'),
        )
      })
      .catch((e: unknown) => toast.error(apiError(e)))
  }
  const busy = save.isPending || complete.isPending
  // the three ticks are needed to PASS an application's inspection, never to fail it
  const ticksMissing =
    open && preview?.result === 'PASS' && needsVerification(data) && !verificationDone(data)

  return (
    <div className="grid gap-4">
      <PageHeader
        title={`${t('inspection.title')} · ${data.inspection_no}`}
        subtitle={`${t(`kind.${data.kind}`)} · ${data.chassis_no} · ${t('inspection.checklist', { v: data.checklist_version })}`}
        actions={
          <Button asChild variant="outline">
            <Link to="/fitness">{t('back')}</Link>
          </Button>
        }
      />
      {open ? <FeePanel fee={data.fee} /> : null}
      <div className="flex flex-wrap items-center gap-2" aria-live="polite">
        {open && preview ? (
          preview.result === 'INCOMPLETE' ? (
            <StatusChip variant="neutral">
              {t('preview.INCOMPLETE', { n: formatNumber(preview.missing.length, lang) })}
            </StatusChip>
          ) : (
            <StatusChip variant={preview.result === 'PASS' ? 'good' : 'critical'}>
              {t(`preview.${preview.result}`)}
            </StatusChip>
          )
        ) : (
          <ResultChip result={data.result} />
        )}
        <span className="text-xs text-muted">{formatDateTime(data.inspected_at, lang)}</span>
      </div>

      <InspectionContextPanel data={data} />
      <ChipCheckPanel data={data} />

      <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('inspection.items')}>
        {data.items.map((item) => {
          const r = rows[item.code] ?? initial(item)
          const state = itemState(item, r)
          const limit = item.limit_value ?? item.limit
          return (
            <li
              key={item.code}
              data-testid={`item-${item.code}`}
              className={`grid gap-2 rounded-xl border p-3 ${state === 'fail' ? 'border-bad bg-bad/5' : 'border-line bg-surface'}`}
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{name(item)}</span>
                <StatusChip variant={item.is_mandatory ? 'critical' : 'neutral'}>
                  {item.is_mandatory ? t('inspection.mandatory') : t('inspection.optional')}
                </StatusChip>
                {state !== 'open' ? (
                  <StatusChip variant={state === 'pass' ? 'good' : 'critical'}>
                    {t(`item.${state}`)}
                  </StatusChip>
                ) : null}
              </div>
              <p className="m-0 text-sm text-muted">{criteria(item)}</p>
              {item.measure_unit && !open ? (
                <p className="m-0 text-sm">
                  {t('inspection.measuredShown', {
                    value: r.measured === null ? '—' : formatNumber(r.measured, lang),
                    unit: item.measure_unit,
                    limit: limit === null ? '—' : formatNumber(limit, lang),
                  })}
                </p>
              ) : item.measure_unit ? (
                <label className="grid max-w-xs gap-1 text-sm">
                  {t('inspection.measured', { unit: item.measure_unit })}
                  <Input
                    inputMode="decimal"
                    dir="ltr"
                    disabled={!open}
                    value={r.text}
                    onChange={(e) => {
                      const text = e.target.value
                      const num = text.trim() === '' ? null : Number(text)
                      set(item.code, {
                        text,
                        measured: num !== null && Number.isFinite(num) ? num : null,
                      })
                    }}
                    className="min-h-11 rounded-md border border-line bg-surface px-2 text-ink"
                  />
                  {limit !== null ? (
                    <span className="text-xs text-muted">
                      {t('inspection.limit', {
                        limit: formatNumber(limit, lang),
                        unit: item.measure_unit,
                      })}
                    </span>
                  ) : null}
                </label>
              ) : null}
              <div role="group" aria-label={name(item)} className="flex flex-wrap gap-2">
                {([true, false] as const).map((v) => (
                  <Button
                    key={String(v)}
                    type="button"
                    variant={r.passed === v ? 'default' : 'outline'}
                    aria-pressed={r.passed === v}
                    disabled={!open}
                    className="min-h-11 min-w-24"
                    onClick={() => set(item.code, { passed: v })}
                  >
                    {v ? t('item.passBtn') : t('item.failBtn')}
                  </Button>
                ))}
              </div>
              {open ? (
                <>
                  <label className="grid gap-1 text-sm">
                    {t('inspection.remarks')}
                    <input
                      value={r.remarks}
                      maxLength={300}
                      onChange={(e) => set(item.code, { remarks: e.target.value })}
                      className="min-h-11 rounded-md border border-line bg-surface px-2 text-ink"
                    />
                  </label>
                  <FileUpload
                    purpose="VEHICLE_PHOTO"
                    disabled={busy}
                    onUploaded={(f) => set(item.code, { photo: f.id })}
                  />
                  {r.photo ? (
                    <span className="text-xs text-muted">✓ {t('inspection.photo')}</span>
                  ) : null}
                </>
              ) : r.remarks ? (
                <p className="m-0 text-sm">{r.remarks}</p>
              ) : null}
            </li>
          )
        })}
      </ul>

      {open ? (
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" className="min-h-11" disabled={busy} onClick={() => run(false)}>
            {t('inspection.save')}
          </Button>
          <Button
            className="min-h-11"
            disabled={
              busy ||
              preview?.result === 'INCOMPLETE' ||
              ticksMissing ||
              partsUnanswered ||
              chipUntapped
            }
            onClick={() => run(true)}
          >
            {t('inspection.complete')}
          </Button>
          {/* the same words as at the top of this long page: the button cannot be undone */}
          {preview.result === 'FAIL' ? (
            <span className="self-center" data-testid="finish-result">
              <StatusChip variant="critical">{t('preview.FAIL')}</StatusChip>
            </span>
          ) : null}
          {partsUnanswered ? (
            <span className="self-center text-sm text-muted">{t('parts.needed')}</span>
          ) : null}
          {chipUntapped ? (
            <span className="self-center text-sm text-muted">{t('chip.needed')}</span>
          ) : null}
          {ticksMissing ? (
            <span className="self-center text-sm text-muted">
              {t('inspection.verificationNeeded')}
            </span>
          ) : null}
        </div>
      ) : (
        <Completed
          data={data}
          onReinspect={() => {
            reinspect
              .mutateAsync(data.id)
              .then((n) => navigate(`/fitness/inspections/${n.id}`))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      )}
    </div>
  )
}

/** A passed inspection still waits for a decision on its application (the inspector's own step,
 * then the countersign): name the open step and link to its task. */
function NextApproval({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const steps = useWorkflowProgress(applicationId).data?.steps ?? []
  const step = steps.find((s) => s.tasks.some((task) => task.status === 'PENDING'))
  const task = step?.tasks.find((x) => x.status === 'PENDING')
  if (!step || !task) return null
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-lg border border-warn bg-warn/10 p-3 text-sm">
      <span>{t('inspection.nextStep', { step: lang === 'bn' ? step.name_bn : step.name_en })}</span>
      <Button asChild className="min-h-11">
        <Link to={`/approvals/${task.id}`}>{t('inspection.openTask')}</Link>
      </Button>
    </div>
  )
}

function Completed({ data, onReinspect }: { data: Inspection; onReinspect: () => void }) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const apiError = useApiError()
  const cert = data.certificate
  // the stored summary is English: in Bangla the same list is written from the answers
  const defects =
    lang === 'bn'
      ? [
          ...data.items.filter((i) => i.passed === false).map((i) => i.name_bn),
          ...(data.serial_checks ?? [])
            .filter((p) => p.matches === false)
            .map((p) => `${p.label_bn} ${t('parts.differs')}`),
          ...(data.chip_check?.result?.outcome === 'FAIL'
            ? [`${t('chip.title')}: ${t('result.FAIL')}`]
            : []),
        ].join(', ')
      : ''
  return (
    <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
      <h3 className="m-0 text-sm font-semibold">{t('inspection.outcome')}</h3>
      <SignOff
        inspector={data.inspector_name}
        inspectorDesignation={data.inspector_designation}
        inspectedAt={data.inspected_at}
        countersigner={cert?.countersigned_by_name ?? null}
        countersignerDesignation={cert?.countersigned_by_designation ?? null}
        countersignedAt={cert?.countersigned_at ?? null}
        noCountersign={!cert && data.result === 'FAIL'}
      />
      {cert ? (
        <div className="flex flex-wrap items-center gap-2">
          <span>{cert.cert_no}</span>
          <CertificateChip status={cert.status} />
          <Button
            variant="outline"
            className="min-h-11"
            onClick={() =>
              void certificatePdf(cert.id).catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('cert.pdf')}
          </Button>
        </div>
      ) : null}
      {cert?.status === 'PENDING_COUNTERSIGN' && data.application_id ? (
        <NextApproval applicationId={data.application_id} />
      ) : null}
      {data.has_defect_notice ? (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm">{defects || data.defects_summary}</span>
          <Button
            variant="outline"
            className="min-h-11"
            onClick={() =>
              void defectNoticePdf(data.id).catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('defect.pdf')}
          </Button>
        </div>
      ) : null}
      {data.needs_reinspection ? (
        data.reinspection_block ? (
          <p role="status" className="m-0 text-sm text-warn">
            {lang === 'bn'
              ? data.reinspection_block.message_bn
              : data.reinspection_block.message_en}
          </p>
        ) : (
          <Button className="min-h-11 justify-self-start" onClick={onReinspect}>
            {t('inspection.reinspect')}
          </Button>
        )
      ) : null}
    </section>
  )
}
