import { useId, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { AUDIT_ACTIONS, EMPTY_FILTERS, type AuditFilterValues } from '../types'

interface Props {
  value: AuditFilterValues
  onApply: (next: AuditFilterValues) => void
}

export function AuditFilters({ value, onApply }: Props) {
  const { t } = useTranslation('audit')
  const id = useId()
  const [draft, setDraft] = useState<AuditFilterValues>(value)
  const set = (key: keyof AuditFilterValues) => (v: string) => setDraft({ ...draft, [key]: v })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    onApply(draft)
  }
  const reset = () => {
    setDraft(EMPTY_FILTERS)
    onApply(EMPTY_FILTERS)
  }

  const text = (key: keyof AuditFilterValues, label: string, type = 'text') => (
    <div className="grid gap-1">
      <Label htmlFor={`${id}-${key}`}>{label}</Label>
      <Input
        id={`${id}-${key}`}
        type={type}
        value={draft[key]}
        onChange={(e) => set(key)(e.target.value)}
        className="min-h-11"
      />
    </div>
  )

  return (
    <form
      onSubmit={submit}
      aria-label={t('filters.label')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2 lg:grid-cols-3"
    >
      {text('entity', t('filters.entity'))}
      {text('entity_id', t('filters.entityId'))}
      {text('actor', t('filters.actor'))}
      <div className="grid gap-1">
        <Label htmlFor={`${id}-action`}>{t('filters.action')}</Label>
        <select
          id={`${id}-action`}
          value={draft.action}
          onChange={(e) => set('action')(e.target.value)}
          className="min-h-11 rounded-md border border-line bg-surface px-2 text-ink"
        >
          <option value="">{t('filters.all')}</option>
          {AUDIT_ACTIONS.map((a) => (
            <option key={a} value={a}>
              {t(`action.${a}`)}
            </option>
          ))}
        </select>
      </div>
      {text('date_from', t('filters.dateFrom'), 'date')}
      {text('date_to', t('filters.dateTo'), 'date')}
      <div className="flex flex-wrap items-end gap-2 sm:col-span-2 lg:col-span-3">
        <Button type="submit" className="min-h-11">
          {t('filters.search')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={reset}>
          {t('filters.reset')}
        </Button>
      </div>
    </form>
  )
}
