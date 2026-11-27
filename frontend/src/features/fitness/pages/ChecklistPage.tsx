import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useChecklists, useCreateChecklist } from '../api/fitnessApi'
import type { Checklist, ChecklistInput } from '../types'

type Draft = ChecklistInput['items'][number]

// the limit rules the server knows (regulated values live in the rule table, not here)
const LIMIT_RULES = ['', 'HORN_MAX_DB', 'MAX_SPEED_KMH']

function fromChecklist(c: Checklist): Draft[] {
  return c.items.map((i) => ({
    code: i.code,
    name_bn: i.name_bn,
    name_en: i.name_en,
    criteria_bn: i.criteria_bn,
    criteria_en: i.criteria_en,
    is_mandatory: i.is_mandatory,
    measure_unit: i.measure_unit,
    limit_rule: i.limit_rule,
  }))
}

const blank = (): Draft => ({
  code: '',
  name_bn: '',
  name_en: '',
  criteria_bn: '',
  criteria_en: '',
  is_mandatory: true,
  measure_unit: '',
  limit_rule: '',
})

/** `/police/checklist`: the checklist in force and a form that publishes the next version (W6.2).
 *  A new version ends the old one on its start date; inspections already started keep theirs. */
export default function ChecklistPage() {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const apiError = useApiError()
  const q = useChecklists()
  const create = useCreateChecklist()
  const [editing, setEditing] = useState(false)
  const [version, setVersion] = useState('')
  const [from, setFrom] = useState('')
  const [ref, setRef] = useState('')
  const [items, setItems] = useState<Draft[]>([])

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const current = q.data.find((c) => c.effective_to === null) ?? q.data[0]

  const start = () => {
    setItems(current ? fromChecklist(current) : [blank()])
    setVersion('')
    setFrom('')
    setRef('')
    setEditing(true)
  }
  const patch = (i: number, p: Partial<Draft>) =>
    setItems((rows) => rows.map((r, k) => (k === i ? { ...r, ...p } : r)))
  const name = (o: { name_bn: string; name_en: string }) =>
    lang === 'bn' ? o.name_bn : o.name_en || o.name_bn
  const publish = () =>
    create
      .mutateAsync({ version, effective_from: from, approved_ref: ref, items })
      .then(() => {
        toast.success(t('checklist.published'))
        setEditing(false)
      })
      .catch((e: unknown) => toast.error(apiError(e)))
  const ready =
    version.trim() !== '' &&
    from !== '' &&
    items.length > 0 &&
    items.every((i) => i.code.trim() && i.name_bn.trim() && i.name_en.trim())

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('checklist.title')}
        subtitle={t('checklist.subtitle')}
        actions={
          editing ? null : (
            <Button className="min-h-11" onClick={start}>
              {t('checklist.newVersion')}
            </Button>
          )
        }
      />

      {editing ? (
        <section
          className="grid gap-3 rounded-xl border border-line bg-surface p-4"
          aria-label={t('checklist.newVersion')}
        >
          <div className="grid gap-2 sm:grid-cols-3">
            <label className="grid gap-1 text-sm">
              {t('checklist.version')}
              <Input
                className="min-h-11"
                dir="ltr"
                value={version}
                onChange={(e) => setVersion(e.target.value)}
              />
            </label>
            <label className="grid gap-1 text-sm">
              {t('checklist.effectiveFrom')}
              <Input
                className="min-h-11"
                type="date"
                value={from}
                onChange={(e) => setFrom(e.target.value)}
              />
            </label>
            <label className="grid gap-1 text-sm">
              {t('checklist.approvedRef')}
              <Input className="min-h-11" value={ref} onChange={(e) => setRef(e.target.value)} />
            </label>
          </div>
          <ul className="m-0 grid list-none gap-3 p-0">
            {items.map((it, i) => (
              <li key={i} className="grid gap-2 rounded-xl border border-line p-3">
                <div className="grid gap-2 sm:grid-cols-3">
                  <label className="grid gap-1 text-sm">
                    {t('checklist.code')}
                    <Input
                      className="min-h-11"
                      dir="ltr"
                      value={it.code}
                      onChange={(e) => patch(i, { code: e.target.value.toUpperCase() })}
                    />
                  </label>
                  <label className="grid gap-1 text-sm">
                    {t('checklist.nameBn')}
                    <Input
                      className="min-h-11"
                      value={it.name_bn}
                      onChange={(e) => patch(i, { name_bn: e.target.value })}
                    />
                  </label>
                  <label className="grid gap-1 text-sm">
                    {t('checklist.nameEn')}
                    <Input
                      className="min-h-11"
                      value={it.name_en}
                      onChange={(e) => patch(i, { name_en: e.target.value })}
                    />
                  </label>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  <label className="grid gap-1 text-sm">
                    {t('checklist.criteriaBn')}
                    <Input
                      className="min-h-11"
                      value={it.criteria_bn ?? ''}
                      onChange={(e) => patch(i, { criteria_bn: e.target.value })}
                    />
                  </label>
                  <label className="grid gap-1 text-sm">
                    {t('checklist.criteriaEn')}
                    <Input
                      className="min-h-11"
                      value={it.criteria_en ?? ''}
                      onChange={(e) => patch(i, { criteria_en: e.target.value })}
                    />
                  </label>
                </div>
                <div className="flex flex-wrap items-end gap-3">
                  <label className="flex min-h-11 items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      className="size-5"
                      checked={it.is_mandatory}
                      onChange={(e) => patch(i, { is_mandatory: e.target.checked })}
                    />
                    {t('inspection.mandatory')}
                  </label>
                  <label className="grid gap-1 text-sm">
                    {t('checklist.unit')}
                    <Input
                      className="min-h-11 w-24"
                      dir="ltr"
                      value={it.measure_unit ?? ''}
                      onChange={(e) => patch(i, { measure_unit: e.target.value })}
                    />
                  </label>
                  <label className="grid gap-1 text-sm">
                    {t('checklist.limitRule')}
                    <select
                      className="min-h-11 rounded-md border border-line bg-surface px-2 text-ink"
                      value={it.limit_rule ?? ''}
                      onChange={(e) => patch(i, { limit_rule: e.target.value })}
                    >
                      {LIMIT_RULES.map((r) => (
                        <option key={r} value={r}>
                          {r || t('checklist.noLimit')}
                        </option>
                      ))}
                    </select>
                  </label>
                  <Button
                    type="button"
                    variant="outline"
                    className="min-h-11"
                    onClick={() => setItems((rows) => rows.filter((_, k) => k !== i))}
                  >
                    {t('checklist.remove')}
                  </Button>
                </div>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() => setItems((rows) => [...rows, blank()])}
            >
              {t('checklist.addItem')}
            </Button>
            <Button className="min-h-11" disabled={!ready || create.isPending} onClick={publish}>
              {t('checklist.publish')}
            </Button>
            <Button variant="outline" className="min-h-11" onClick={() => setEditing(false)}>
              {t('checklist.cancel')}
            </Button>
          </div>
        </section>
      ) : null}

      {q.data.map((c) => (
        <section
          key={c.id}
          className="grid gap-2 rounded-xl border border-line bg-surface p-4"
          data-testid={`checklist-${c.version}`}
        >
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="m-0 text-base font-semibold">
              {t('checklist.versionTitle', { v: c.version })}
            </h2>
            <StatusChip variant={c.effective_to === null ? 'good' : 'neutral'}>
              {c.effective_to === null
                ? t('checklist.inForce')
                : t('checklist.endedOn', { date: formatDate(c.effective_to, lang) })}
            </StatusChip>
            <span className="text-sm text-muted">
              {t('checklist.from', { date: formatDate(c.effective_from, lang) })}
            </span>
          </div>
          <ul className="m-0 grid list-none gap-1 p-0 text-sm">
            {c.items.map((i) => (
              <li key={i.code}>
                {name(i)}
                {i.is_mandatory ? '' : ` (${t('inspection.optional')})`}
                {i.measure_unit ? ` · ${i.measure_unit}` : ''}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
