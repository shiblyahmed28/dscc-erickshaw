import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useOffices } from '@/features/iam/api/iamApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { formatDate, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAddPosting } from '../api/staffProfileApi'
import type { StaffProfile } from '../types'

const EMPTY = {
  office_id: '',
  from_date: '',
  to_date: '',
  designation_bn: '',
  designation_en: '',
  order_no: '',
}

/** Posting history (append only; an open posting is closed the day before the next one starts). */
export function PostingsTab({ profile, userId }: { profile: StaffProfile; userId: string }) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const apiError = useApiError()
  const offices = useOffices()
  const add = useAddPosting(userId)
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState<string | null>(null)
  const set = (k: keyof typeof EMPTY, v: string) => setForm((f) => ({ ...f, [k]: v }))

  const save = () => {
    setError(null)
    if (!form.office_id || !form.from_date) {
      setError(t('staff.postingRequired'))
      return
    }
    add
      .mutateAsync({ ...form, to_date: form.to_date || null })
      .then(() => {
        setForm(EMPTY)
        toast.success(t('staff.saved'))
      })
      .catch((e: unknown) => setError(apiError(e)))
  }

  return (
    <div className="grid gap-4">
      <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('staff.postings')}>
        {profile.postings.length === 0 ? (
          <li className="text-sm text-muted">{t('staff.noPostings')}</li>
        ) : (
          profile.postings.map((p) => (
            <li key={p.id} className="grid gap-0.5 rounded-lg border border-line bg-surface p-3">
              <strong>
                {pickLang(p.office as unknown as Record<string, unknown>, 'name', lang)}
              </strong>
              <span>{pickLang(p as unknown as Record<string, unknown>, 'designation', lang)}</span>
              <span className="text-sm text-muted">
                {formatDate(p.from_date, lang)} –{' '}
                {p.to_date ? formatDate(p.to_date, lang) : t('staff.present')}
                {p.order_no ? ` · ${p.order_no}` : ''}
              </span>
            </li>
          ))
        )}
      </ul>
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">{t('staff.addPosting')}</legend>
        <Field label={t('form.office')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={form.office_id}
              onChange={(e) => set('office_id', e.target.value)}
            >
              <option value="">—</option>
              {(offices.data ?? []).map((o) => (
                <option key={o.id} value={o.id}>
                  {pickLang(o as unknown as Record<string, unknown>, 'name', lang)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('staff.orderNo')}
          value={form.order_no}
          onChange={(e) => set('order_no', e.target.value)}
        />
        <TextField
          label={t('form.designationBn')}
          value={form.designation_bn}
          onChange={(e) => set('designation_bn', e.target.value)}
        />
        <TextField
          label={t('form.designationEn')}
          value={form.designation_en}
          onChange={(e) => set('designation_en', e.target.value)}
        />
        <TextField
          label={t('staff.from')}
          type="date"
          value={form.from_date}
          onChange={(e) => set('from_date', e.target.value)}
        />
        <TextField
          label={t('staff.to')}
          type="date"
          value={form.to_date}
          onChange={(e) => set('to_date', e.target.value)}
        />
        {error ? (
          <p role="alert" className="m-0 text-sm text-bad sm:col-span-2">
            {error}
          </p>
        ) : null}
        <Button className="min-h-11 justify-self-start" onClick={save} disabled={add.isPending}>
          {t('staff.addPosting')}
        </Button>
      </fieldset>
    </div>
  )
}
