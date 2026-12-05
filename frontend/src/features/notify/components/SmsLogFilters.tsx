import { useId, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { EMPTY_SMS_LOG_FILTERS, type SmsLogFilters } from '../types'

interface Props {
  value: SmsLogFilters
  onApply: (next: SmsLogFilters) => void
}

/** The filters of the SMS log: by event, by state, by phone number, and the one-time codes only. */
export function SmsLogFilters({ value, onApply }: Props) {
  const { t } = useTranslation('notify')
  const id = useId()
  const [draft, setDraft] = useState<SmsLogFilters>(value)
  const set = (key: keyof SmsLogFilters) => (v: string) => setDraft({ ...draft, [key]: v })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    onApply(draft)
  }
  const reset = () => {
    setDraft(EMPTY_SMS_LOG_FILTERS)
    onApply(EMPTY_SMS_LOG_FILTERS)
  }

  return (
    <form
      onSubmit={submit}
      aria-label={t('smsLog.filters.label')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2 lg:grid-cols-4"
    >
      <div className="grid gap-1">
        <Label htmlFor={`${id}-event`}>{t('smsLog.filters.event')}</Label>
        <Input
          id={`${id}-event`}
          value={draft.event_code}
          onChange={(e) => set('event_code')(e.target.value)}
          className="min-h-11"
        />
      </div>
      <div className="grid gap-1">
        <Label htmlFor={`${id}-status`}>{t('smsLog.filters.status')}</Label>
        <select
          id={`${id}-status`}
          value={draft.status}
          onChange={(e) => set('status')(e.target.value)}
          className="min-h-11 rounded-md border border-line bg-surface px-2 text-ink"
        >
          <option value="">{t('smsLog.filters.all')}</option>
          <option value="PENDING">{t('smsLog.status.PENDING')}</option>
          <option value="SENT">{t('smsLog.status.SENT')}</option>
          <option value="FAILED">{t('smsLog.status.FAILED')}</option>
          <option value="FAILED_PERMANENT">{t('smsLog.status.FAILED_PERMANENT')}</option>
          <option value="FAILED_PROVIDER">{t('smsLog.status.FAILED_PROVIDER')}</option>
        </select>
      </div>
      <div className="grid gap-1">
        <Label htmlFor={`${id}-recipient`}>{t('smsLog.filters.recipient')}</Label>
        <Input
          id={`${id}-recipient`}
          value={draft.recipient}
          onChange={(e) => set('recipient')(e.target.value)}
          className="min-h-11"
        />
      </div>
      <div className="grid gap-1">
        <Label htmlFor={`${id}-otp`}>{t('smsLog.filters.otp')}</Label>
        <select
          id={`${id}-otp`}
          value={draft.otp}
          onChange={(e) => set('otp')(e.target.value)}
          className="min-h-11 rounded-md border border-line bg-surface px-2 text-ink"
        >
          <option value="">{t('smsLog.filters.all')}</option>
          <option value="1">{t('smsLog.filters.otpOnly')}</option>
        </select>
      </div>
      <div className="flex flex-wrap items-end gap-2 sm:col-span-2 lg:col-span-4">
        <Button type="submit" className="min-h-11">
          {t('smsLog.filters.search')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={reset}>
          {t('smsLog.filters.reset')}
        </Button>
      </div>
    </form>
  )
}
