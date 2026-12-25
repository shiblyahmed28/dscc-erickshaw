import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { PhotoThumb } from '@/features/chassis/components/PhotoThumb'
import { DocumentGallery } from '@/shared/files/DocumentGallery'
import { formatClock, formatDate, formatMoney, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useInspectionContext, useSaveVerification } from '../api/fitnessApi'
import { VERIFICATION_KEYS as KEYS } from '../lib/verification'
import type { Inspection, VerificationKey } from '../types'

/**
 * What the police inspector compares (W6.2): the application and its booking, the manufacturer's
 * data against the applicant's entries (mismatches marked), the documents, the NID check, the
 * violation history, then the three ticks and notes. Read-only once the inspection is completed.
 */
export function InspectionContextPanel({ data }: { data: Inspection }) {
  const { t } = useTranslation('fitness')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  // a count or a measure in the digits of the page; a serial number as it is stamped
  const amount = (key: string, v: string) =>
    lang === 'bn' && !/_no$|number/.test(key) && /^\d+(\.\d+)?$/.test(v) ? toBnDigits(v) : v || '—'
  const apiError = useApiError()
  const open = data.completed_at === null
  const q = useInspectionContext(data.id, data.application_id !== null)
  const save = useSaveVerification(data.id)
  const [notes, setNotes] = useState(data.notes ?? '')
  // shown at once and saved in turn: on a slow line quick ticks one after another were lost
  const [ticks, setTicks] = useState<Partial<Record<VerificationKey, boolean>>>({})
  const pick = (bn: string, en: string) => (lang === 'bn' ? bn : en || bn)

  if (data.application_id === null) return null
  if (q.isLoading) return <LoadingState />
  const ctx = q.data
  if (!ctx) return null

  const tick = (key: VerificationKey, value: boolean) => {
    setTicks((t) => ({ ...t, [key]: value }))
    save.mutateAsync({ verification: { [key]: value } }).catch((e: unknown) => {
      setTicks((t) => ({ ...t, [key]: !value }))
      toast.error(apiError(e))
    })
  }
  const match = (key: string, value: boolean) =>
    void save
      .mutateAsync({ serial_matches: { [key]: value } })
      .catch((e: unknown) => toast.error(apiError(e)))
  const saveNotes = () => {
    if (notes.trim() === (data.notes ?? '').trim()) return
    save.mutateAsync({ notes }).catch((e: unknown) => toast.error(apiError(e)))
  }
  const docs = ctx.documents
    .filter((d) => d.file_id)
    .map((d) => ({
      fileId: d.file_id as string,
      label: ta(`docType.${d.subtype === 'SIGNATURE' ? d.subtype : d.doc_type}`, {
        defaultValue: d.doc_type,
      }),
    }))

  return (
    <section
      className="grid gap-4 rounded-xl border border-line bg-surface p-4"
      aria-label={t('context.title')}
      data-testid="inspection-context"
    >
      <h3 className="m-0 text-base font-semibold">{t('context.title')}</h3>

      {ctx.chassis_not_in_master ? (
        <p
          role="alert"
          data-testid="chassis-not-in-master"
          className="m-0 rounded-md border border-bad bg-bad/10 p-2 text-sm text-bad"
        >
          {ta('chassisReview.notInMaster')}
        </p>
      ) : null}
      {ctx.application ? (
        <p className="m-0 text-sm">
          <span className="font-semibold">{ctx.application.application_no}</span> ·{' '}
          {pick(ctx.application.applicant_name_bn, ctx.application.applicant_name_en)} ·{' '}
          {pick(ctx.application.zone_bn, ctx.application.zone_en)}
          {ctx.application.division_bn
            ? ` · ${pick(ctx.application.division_bn, ctx.application.division_en)}`
            : ''}
        </p>
      ) : null}
      {ctx.booking ? (
        <p className="m-0 text-sm text-muted">
          {t('context.booking', {
            date: ctx.booking.scheduled_on ? formatDate(ctx.booking.scheduled_on, lang) : '—',
            time: formatClock(ctx.booking.start_time, lang) || '—',
            place: pick(ctx.booking.place_bn, ctx.booking.place_en) || '—',
          })}
        </p>
      ) : null}

      <div className="grid gap-2">
        <h4 className="m-0 text-sm font-semibold">
          {t('context.comparison')}
          {ctx.comparison?.manufacturer_name ? ` · ${ctx.comparison.manufacturer_name}` : ''}
        </h4>
        {ctx.comparison && ctx.comparison.has_master ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-start text-muted">
                  <th className="p-1 text-start font-medium">{t('context.field')}</th>
                  <th className="p-1 text-start font-medium">{t('context.manufacturer')}</th>
                  <th className="p-1 text-start font-medium">{t('context.applicant')}</th>
                  <th className="p-1 text-start font-medium">{t('context.match')}</th>
                </tr>
              </thead>
              <tbody>
                {ctx.comparison.rows.map((r) => (
                  <tr
                    key={r.key}
                    data-testid={`cmp-${r.key}`}
                    className={r.match === false ? 'bg-bad/10' : undefined}
                  >
                    <td className="p-1">{pick(r.label_bn, r.label_en)}</td>
                    <td className="p-1" dir="ltr">
                      {amount(r.key, r.manufacturer)}
                    </td>
                    <td className="p-1" dir="ltr">
                      {amount(r.key, r.applicant)}
                    </td>
                    <td className="p-1">
                      {r.match === null ? (
                        <span className="text-muted">—</span>
                      ) : (
                        <StatusChip variant={r.match ? 'good' : 'critical'}>
                          {r.match ? t('context.same') : t('context.differs')}
                        </StatusChip>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="m-0 text-sm text-muted">{t('context.noMaster')}</p>
        )}
      </div>

      {data.serial_checks && data.serial_checks.length > 0 ? (
        <div className="grid gap-2" data-testid="parts-match">
          <h4 className="m-0 text-sm font-semibold">{t('parts.title')}</h4>
          <p className="m-0 text-sm text-muted">{t('parts.hint')}</p>
          {ctx.plate_photo ? (
            <PhotoThumb
              fileId={ctx.plate_photo}
              alt={t('parts.platePhoto')}
              className="max-h-64 w-full max-w-md rounded-md object-contain"
            />
          ) : null}
          <ul className="m-0 grid list-none gap-2 p-0 text-sm">
            {data.serial_checks.map((c) => {
              const label = pick(c.label_bn, c.label_en)
              return (
                <li
                  key={c.key}
                  data-testid={`part-${c.key}`}
                  className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3 ${c.matches === false ? 'border-bad bg-bad/5' : 'border-line'}`}
                >
                  <span>
                    {label}:{' '}
                    <strong className="font-mono" dir="ltr">
                      {c.recorded}
                    </strong>
                  </span>
                  <span role="group" aria-label={label} className="flex gap-2">
                    {([true, false] as const).map((v) => (
                      <Button
                        key={String(v)}
                        type="button"
                        variant={c.matches === v ? 'default' : 'outline'}
                        aria-pressed={c.matches === v}
                        disabled={!open || save.isPending}
                        className="min-h-11"
                        onClick={() => match(c.key, v)}
                      >
                        {v ? t('parts.same') : t('parts.differs')}
                      </Button>
                    ))}
                  </span>
                </li>
              )
            })}
          </ul>
        </div>
      ) : null}

      <div className="grid gap-2">
        <h4 className="m-0 text-sm font-semibold">{t('context.documents')}</h4>
        <DocumentGallery items={docs} empty={t('context.noDocuments')} />
      </div>

      {ctx.nid ? (
        <p className="m-0 text-sm">
          <span className="font-semibold">{t('context.nid')}:</span>{' '}
          {ctx.nid.has_nid ? <span dir="ltr">{ctx.nid.nid}</span> : t('context.noNid')} ·{' '}
          {ctx.nid.check
            ? t('context.nidCheck', {
                status: t(`context.checkStatus.${ctx.nid.check.status}`, {
                  defaultValue: ctx.nid.check.status,
                }),
              })
            : t('context.nidNotChecked')}
        </p>
      ) : null}

      <div className="grid gap-1">
        <h4 className="m-0 text-sm font-semibold">{t('context.violations')}</h4>
        {ctx.violations?.available && ctx.violations.items.length > 0 ? (
          <ul className="m-0 grid list-none gap-1 p-0 text-sm" aria-label={t('context.violations')}>
            {ctx.violations.items.map((r) => (
              <li key={r.number} className="flex flex-wrap gap-2">
                <span className="font-mono">{r.number}</span>
                <span>{formatDate(r.on, lang)}</span>
                <span>{pick(r.title_bn, r.title_en)}</span>
                {r.amount ? <span>{formatMoney(r.amount, lang)}</span> : null}
                <span>{t(`context.recordStatus.${r.status}`, { defaultValue: r.status })}</span>
                {r.unpaid ? <strong className="text-bad">{t('context.unpaid')}</strong> : null}
              </li>
            ))}
          </ul>
        ) : (
          <p className="m-0 text-sm text-muted">
            {ctx.violations?.available ? t('context.noViolations') : t('context.violationsLater')}
          </p>
        )}
      </div>

      <fieldset className="m-0 grid gap-2 border-0 p-0">
        <legend className="mb-1 text-sm font-semibold">{t('context.ticks')}</legend>
        {KEYS.map((k) => (
          <label key={k} className="flex min-h-11 items-center gap-3 text-sm">
            <input
              type="checkbox"
              className="size-5"
              checked={ticks[k] ?? data.verification?.[k] === true}
              disabled={!open}
              onChange={(e) => tick(k, e.target.checked)}
            />
            {t(`context.tick.${k}`)}
          </label>
        ))}
      </fieldset>

      <label className="grid gap-1 text-sm">
        {t('context.notes')}
        <textarea
          rows={3}
          maxLength={2000}
          value={notes}
          disabled={!open}
          onChange={(e) => setNotes(e.target.value)}
          onBlur={saveNotes}
          className="rounded-md border border-line bg-surface p-2 text-ink"
        />
      </label>
    </section>
  )
}
