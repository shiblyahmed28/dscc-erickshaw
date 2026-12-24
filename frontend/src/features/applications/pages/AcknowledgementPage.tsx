import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatDate, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useApplication } from '../api/applicationApi'

/** Print view: opens the browser's print dialog so the counter can hand the applicant a slip. */
export default function AcknowledgementPage() {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const { id } = useParams()
  const q = useApplication(id)
  const ready = Boolean(q.data)
  useEffect(() => {
    if (!ready) return
    const timer = setTimeout(() => window.print?.(), 400)
    return () => clearTimeout(timer)
  }, [ready])
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={q.isError ? apiError(q.error) : t('detail.notFound')} />
  const app = q.data
  const owner = app.form_data.owner?.summary as
    { name_bn: string; name_en: string; nid: string } | undefined
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)
  return (
    <article className="mx-auto grid max-w-2xl gap-4 rounded-xl border border-line bg-surface p-8 print:border-0 print:p-0">
      <h2 className="m-0 text-xl font-semibold">{t('done.ack')}</h2>
      <p className="m-0 text-sm">{t('done.ackText')}</p>
      <dl className="m-0 grid gap-2 sm:grid-cols-2">
        <div>
          <dt className="text-xs text-muted">{t('done.number')}</dt>
          <dd className="m-0 text-lg font-semibold">{app.application_no}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('detail.type')}</dt>
          <dd className="m-0">{t(`type.${app.type}`)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('done.applicant')}</dt>
          <dd className="m-0">
            {owner ? (lang === 'bn' ? owner.name_bn : owner.name_en || owner.name_bn) : '—'}{' '}
            <span dir="ltr" className="font-mono text-xs">
              {digits(owner?.nid ?? '')}
            </span>
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('done.received')}</dt>
          <dd className="m-0">{formatDate(app.submitted_at ?? app.created_at, lang)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('detail.sla')}</dt>
          <dd className="m-0">
            {app.type === 'NEW' || app.type === 'REGULARISE'
              ? t('done.dueAfterFee')
              : app.sla_due_on
                ? formatDate(app.sla_due_on, lang)
                : '—'}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('detail.vehicle')}</dt>
          <dd className="m-0" dir="ltr">
            {String(app.form_data.vehicle?.summary?.chassis_no ?? '—')}
          </dd>
        </div>
      </dl>
      <div className="print:hidden">
        <Button onClick={() => window.print?.()}>{t('done.print')}</Button>
      </div>
    </article>
  )
}
