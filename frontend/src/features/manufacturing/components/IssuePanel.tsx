import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { QuotaField } from '@/features/manufacturing/components/QuotaField'
import { parseQuota } from '@/features/manufacturing/quota'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useIssue, useIssuePreview } from '../api/manufacturingApi'

/** X5.2: an approved, paid manufacturer application. The officer checks what will be made and
 * issues it. The company login e-mail can be corrected only when the company's own address cannot
 * be used (the server holds the same rule). */
export function IssuePanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const apiError = useApiError()
  const q = useIssuePreview(applicationId)
  const issue = useIssue(applicationId)
  const [email, setEmail] = useState<string | null>(null)
  const [quota, setQuota] = useState('')
  const [asking, setAsking] = useState(false)

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const data = q.data
  if (!data.waiting) return null
  const login = (email ?? data.login_email).trim()
  const number = data.quota ?? parseQuota(quota)
  const company = lang === 'bn' ? data.company_bn : data.company_en || data.company_bn

  return (
    <section
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      aria-labelledby="manufacturer-issue"
    >
      <h2 id="manufacturer-issue" className="m-0 text-base font-semibold">
        {t('issue.title')}
      </h2>
      <p className="m-0">
        {company} · {data.model_name}
      </p>
      <p className="m-0 text-sm text-muted">{t('issue.help')}</p>
      {data.quota !== null ? (
        <p className="m-0">{t('issue.quotaSet', { quota: formatNumber(data.quota, lang) })}</p>
      ) : (
        <QuotaField label={t('issue.quota')} value={quota} onChange={setQuota} />
      )}
      {data.email_usable ? (
        <p className="m-0 break-words">{t('issue.emailFixed', { email: data.login_email })}</p>
      ) : (
        <>
          <Field label={t('issue.email')}>
            {(id) => (
              <Input
                id={id}
                type="email"
                className="min-h-11"
                value={email ?? data.login_email}
                onChange={(e) => setEmail(e.target.value)}
              />
            )}
          </Field>
          {email === null ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {t('issue.emailTaken')}
            </p>
          ) : null}
        </>
      )}
      <Button
        className="min-h-11 justify-self-start"
        disabled={!login || number === null || issue.isPending}
        onClick={() => setAsking(true)}
      >
        {t('issue.do')}
      </Button>
      <ConfirmDialog
        open={asking}
        title={t('issue.do')}
        description={t('issue.confirm', { email: login })}
        onCancel={() => setAsking(false)}
        onConfirm={() => {
          setAsking(false)
          issue.mutate(
            { login_email: login, quota: number },
            {
              onSuccess: () => toast.success(t('issue.done')),
              onError: (e) => toast.error(apiError(e)),
            },
          )
        }}
      />
    </section>
  )
}
