import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { todayInDhaka } from '@/shared/i18n/today'
import {
  type NumberFormat,
  useNumberFormat,
  useNumberPreview,
  useSaveNumberFormat,
} from '../api/settingsApi'

const SEPARATORS = ['-', '/', ' ', '.', ''] as const

function Form({ initial }: { initial: NumberFormat }) {
  const { t } = useTranslation('settings')
  const apiError = useApiError()
  const save = useSaveNumberFormat()
  const [f, setF] = useState({
    use_city_prefix: initial.use_city_prefix,
    city_prefix_bn: initial.city_prefix_bn,
    city_prefix_en: initial.city_prefix_en,
    zone_part_mode: initial.zone_part_mode,
    zone_fixed_bn: initial.zone_fixed_bn,
    zone_fixed_en: initial.zone_fixed_en,
    separator: initial.separator,
    serial_digits: initial.serial_digits,
    label_bn: initial.label_bn,
  })
  const [from, setFrom] = useState('')
  const [sample, setSample] = useState({ zone_number: 1, ward: 7, serial: 1 })
  const { label_bn: _label, ...format } = f // the card label is not part of the number
  void _label
  const preview = useNumberPreview({
    ...format,
    zone_letter_bn: 'ক',
    zone_letter_en: 'KA',
    ...sample,
  })
  const set = (patch: Partial<typeof f>) => setF((x) => ({ ...x, ...patch }))
  const num = (v: string, min: number) => Math.max(min, Number(v) || min)
  return (
    <div className="grid gap-4">
      <section
        className="grid gap-1 rounded-2xl border border-line bg-surface p-4"
        aria-label={t('numberFormat.preview')}
        data-testid="number-preview"
      >
        <h2 className="m-0 text-sm font-semibold">{t('numberFormat.preview')}</h2>
        <p className="m-0 text-xl font-semibold">{preview.data?.bn ?? '…'}</p>
        <p className="m-0 text-sm text-muted" dir="ltr">
          {preview.data?.en ?? '…'}
        </p>
        {preview.isError ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {t('numberFormat.previewError')}
          </p>
        ) : null}
        {preview.data ? (
          <p className="m-0 text-xs text-muted">
            {t('numberFormat.today')}: {preview.data.today_bn} · {preview.data.today_gregorian_bn}
          </p>
        ) : null}
      </section>
      <section className="grid gap-2 rounded-2xl border border-line bg-surface p-4 md:grid-cols-3">
        <TextField
          label={t('numberFormat.sampleZone')}
          type="number"
          value={sample.zone_number}
          onChange={(e) => setSample({ ...sample, zone_number: num(e.target.value, 1) })}
        />
        <TextField
          label={t('numberFormat.sampleWard')}
          type="number"
          value={sample.ward}
          onChange={(e) => setSample({ ...sample, ward: num(e.target.value, 0) })}
        />
        <TextField
          label={t('numberFormat.sampleSerial')}
          type="number"
          value={sample.serial}
          onChange={(e) => setSample({ ...sample, serial: num(e.target.value, 1) })}
        />
      </section>
      <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm md:col-span-2">
          <input
            type="checkbox"
            checked={f.use_city_prefix}
            onChange={(e) => set({ use_city_prefix: e.target.checked })}
          />
          {t('numberFormat.usePrefix')}
        </label>
        <TextField
          label={t('numberFormat.prefixBn')}
          disabled={!f.use_city_prefix}
          value={f.city_prefix_bn}
          onChange={(e) => set({ city_prefix_bn: e.target.value })}
        />
        <TextField
          label={t('numberFormat.prefixEn')}
          disabled={!f.use_city_prefix}
          value={f.city_prefix_en}
          onChange={(e) => set({ city_prefix_en: e.target.value })}
        />
        <Field label={t('numberFormat.zoneMode')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={f.zone_part_mode}
              onChange={(e) =>
                set({ zone_part_mode: e.target.value as NumberFormat['zone_part_mode'] })
              }
            >
              {(['BANGLA_LETTER', 'ZONE_NUMBER', 'FIXED', 'NONE'] as const).map((m) => (
                <option key={m} value={m}>
                  {t(`numberFormat.mode.${m}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('numberFormat.separator')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={f.separator}
              onChange={(e) => set({ separator: e.target.value })}
            >
              {SEPARATORS.map((s) => (
                <option key={s} value={s}>
                  {s === ''
                    ? t('numberFormat.noSeparator')
                    : s === ' '
                      ? t('numberFormat.space')
                      : s}
                </option>
              ))}
            </select>
          )}
        </Field>
        {f.zone_part_mode === 'FIXED' ? (
          <>
            <TextField
              label={t('numberFormat.fixedBn')}
              value={f.zone_fixed_bn}
              onChange={(e) => set({ zone_fixed_bn: e.target.value })}
            />
            <TextField
              label={t('numberFormat.fixedEn')}
              value={f.zone_fixed_en}
              onChange={(e) => set({ zone_fixed_en: e.target.value })}
            />
          </>
        ) : null}
        <TextField
          label={t('numberFormat.serialDigits')}
          type="number"
          min={3}
          max={8}
          hint={t('numberFormat.serialHint', { limit: preview.data?.serial_limit ?? '' })}
          value={f.serial_digits}
          onChange={(e) => set({ serial_digits: num(e.target.value, 3) })}
        />
        <TextField
          label={t('numberFormat.cardLabel')}
          hint={t('numberFormat.cardLabelHint')}
          value={f.label_bn}
          onChange={(e) => set({ label_bn: e.target.value })}
        />
      </section>
      <p className="m-0 text-sm text-muted">{t('numberFormat.note')}</p>
      {initial.next ? (
        <p className="m-0 text-sm" role="status">
          {t('numberFormat.scheduled', { date: initial.next.effective_from })}
        </p>
      ) : null}
      <Can perm="settings.number_format_manage">
        <div className="flex flex-wrap items-end gap-3">
          <TextField
            label={t('numberFormat.effectiveFrom')}
            type="date"
            hint={t('numberFormat.effectiveHint')}
            value={from}
            min={todayInDhaka()}
            onChange={(e) => setFrom(e.target.value)}
          />
          <Button
            disabled={save.isPending}
            onClick={() =>
              save
                .mutateAsync(from ? { ...f, effective_from: from } : f)
                .then(() => toast.success(t('numberFormat.saved')))
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('numberFormat.save')}
          </Button>
        </div>
      </Can>
    </div>
  )
}

/** Settings → Registration number: the format of the plate number, with a live preview. */
export default function NumberFormatPage() {
  const { t } = useTranslation('settings')
  const q = useNumberFormat()
  return (
    <div className="grid gap-4">
      <PageHeader title={t('numberFormat.title')} subtitle={t('numberFormat.subtitle')} />
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError || !q.data ? (
        <ErrorState onRetry={() => void q.refetch()} />
      ) : (
        <Form key={q.dataUpdatedAt} initial={q.data} />
      )}
    </div>
  )
}
