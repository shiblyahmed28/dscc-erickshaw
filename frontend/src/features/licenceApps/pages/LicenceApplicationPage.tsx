import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { ManufacturerForm } from '@/features/manufacturing/components/ManufacturerForm'
import { ManufacturerSections } from '@/features/manufacturing/components/ManufacturerSections'
import { useFieldLabel } from '@/features/manufacturing/useFieldLabel'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatDateTime, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useLicenceAppActions, useMyLicenceApp } from '../api/licenceAppApi'

/** A citizen's licence application (X3.2): the fee first; once paid the documents and the
 * submit; then the status and history. Module forms (X5–X7) add their sections here later. */
export default function LicenceApplicationPage() {
  const { t } = useTranslation('licences')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useMyLicenceApp(id)
  const { attach, submit, withdraw } = useLicenceAppActions(id)
  const [asking, setAsking] = useState(false)
  const { t: tm } = useTranslation('manufacturer')
  const label = useFieldLabel()
  const [unsaved, setUnsaved] = useState<string[]>([])
  const [wrong, setWrong] = useState<string[]>([])
  const onDirty = useCallback(
    (name: string, dirty: boolean) =>
      setUnsaved((all) => {
        if (all.includes(name) === dirty) return all
        return dirty ? [...all, name] : all.filter((x) => x !== name)
      }),
    [],
  )

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const app = q.data
  const pick = (v: { bn: string; en: string }) => (lang === 'bn' ? v.bn : v.en || v.bn)
  const failed = (e: unknown) => toast.error(apiError(e))
  const due = app.invoices.find((i) => i.status === 'UNPAID' || i.status === 'PARTIAL')
  const manufacturer = app.type === 'MANUFACTURER_LICENCE'
  const canSubmit =
    app.form_open && app.required_documents.every((d) => !d.missing) && unsaved.length === 0

  return (
    <div className="grid gap-4">
      <PageHeader
        title={ta(`type.${app.type}`)}
        subtitle={app.application_no ? `${t('apps.app.number')}: ${app.application_no}` : undefined}
      />
      <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <div>
          <StatusChip variant={app.state === 'ISSUED' ? 'good' : 'neutral'}>
            {pick(app.state_label)}
          </StatusChip>
        </div>
        <p className="m-0">
          <span className="text-sm text-muted">{t('apps.app.next')}: </span>
          {pick(app.next_action)}
        </p>
        {app.company_login ? (
          <p className="m-0 text-sm">
            {tm('application.companyLogin', { email: app.company_login })}
          </p>
        ) : null}
        {app.licence ? (
          <p className="m-0">
            {t('apps.app.licence')}: <span className="font-mono">{app.licence.licence_no}</span>{' '}
            <Link to="/vehicles" className="underline">
              {t('apps.app.openLicences')}
            </Link>
          </p>
        ) : null}
      </section>

      {(app.state === 'APP_FEE_DUE' || app.state === 'LICENCE_FEE_DUE') && due ? (
        <section className="grid gap-2 rounded-xl border border-warn bg-warn/10 p-4">
          <h2 className="m-0 text-base font-semibold">
            {app.state === 'LICENCE_FEE_DUE'
              ? t('apps.app.licenceFeeTitle')
              : t('apps.app.feeTitle')}
          </h2>
          <p className="m-0 text-sm">
            {app.state === 'LICENCE_FEE_DUE' ? t('apps.app.licenceFeeHelp') : t('apps.app.feeHelp')}
          </p>
          <p className="m-0" aria-label={t('apps.app.invoice')}>
            {due.invoice_no} · {formatMoney(due.total, lang)}
          </p>
          <Button asChild className="min-h-11 justify-self-start">
            <Link to={`/dues/${due.id}/pay`}>{t('apps.app.pay')}</Link>
          </Button>
        </section>
      ) : null}

      {manufacturer && app.form_open ? (
        <ManufacturerForm applicationId={app.id} sections={app.sections} onDirty={onDirty} />
      ) : null}
      {manufacturer && !app.form_open && app.sections.company ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <ManufacturerSections sections={app.sections} />
        </section>
      ) : null}

      {app.form_open ? (
        <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
          <h2 className="m-0 text-base font-semibold">{t('apps.app.documents')}</h2>
          {manufacturer ? null : <p className="m-0 text-sm text-muted">{t('apps.app.formHelp')}</p>}
          <ul className="m-0 grid list-none gap-3 p-0">
            {app.required_documents
              .filter((d) => d.required || app.documents.some((x) => x.key === d.key))
              .map((d) => {
                const added = app.documents.filter((x) => x.key === d.key)
                return (
                  <li key={d.key} className="grid gap-1">
                    <span className="font-semibold">
                      {t(`apps.docs.${d.key}`)}{' '}
                      <span className="text-xs text-muted">
                        ({d.required ? t('apps.app.required') : t('apps.app.optional')}
                        {d.missing ? ` · ${t('apps.app.missing')}` : ''})
                      </span>
                    </span>
                    {added.map((x) => (
                      <span key={x.id} className="text-sm">
                        {x.file_name} · {t(`apps.docStatus.${x.status}`)}
                      </span>
                    ))}
                    <FileUpload
                      purpose="APPLICATION_DOC"
                      endpoint="/citizen/files/"
                      disabled={attach.isPending}
                      onUploaded={(file) =>
                        attach.mutate(
                          { [d.key]: [file.id] },
                          {
                            onSuccess: () => toast.success(t('apps.app.uploaded')),
                            onError: failed,
                          },
                        )
                      }
                    />
                  </li>
                )
              })}
          </ul>
          {unsaved.length > 0 ? (
            <p role="status" className="m-0 text-sm text-warn">
              {tm('application.saveFirst')}: {unsaved.map(label).join(', ')}
            </p>
          ) : null}
          {wrong.length > 0 ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {tm('application.check')}: {wrong.map(label).join(', ')}
            </p>
          ) : null}
          <Button
            className="min-h-11 justify-self-start"
            disabled={!canSubmit || submit.isPending}
            onClick={() => {
              setWrong([])
              submit.mutate(undefined, {
                onSuccess: () => toast.success(t('apps.app.submitted')),
                onError: (e) => {
                  // which fields or whole parts the server refused
                  const data = isApiError(e) && e.code.startsWith('MFR_') ? e.data : undefined
                  const names = data?.fields ?? data?.sections
                  if (Array.isArray(names)) setWrong(names.map(String))
                  failed(e)
                },
              })
            }}
          >
            {t('apps.app.submit')}
          </Button>
        </section>
      ) : null}

      <section className="grid gap-2" aria-labelledby="licence-app-history">
        <h2 id="licence-app-history" className="m-0 text-base font-semibold">
          {t('apps.app.history')}
        </h2>
        <ol className="m-0 grid list-none gap-1 p-0">
          {app.history.map((h) => (
            <li key={`${h.state}-${h.at}`} className="text-sm">
              {pick(h.label)} · <span className="text-muted">{formatDateTime(h.at, lang)}</span>
              {h.note ? <span className="block">{h.note}</span> : null}
            </li>
          ))}
        </ol>
      </section>

      {app.can_withdraw ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          disabled={withdraw.isPending}
          onClick={() => setAsking(true)}
        >
          {t('apps.app.withdraw')}
        </Button>
      ) : null}
      <ConfirmDialog
        open={asking}
        title={t('apps.app.withdraw')}
        description={t('apps.app.withdrawHelp')}
        requireReason
        destructive
        onCancel={() => setAsking(false)}
        onConfirm={(reason) => {
          withdraw.mutate(reason, {
            onSuccess: () => toast.success(t('apps.app.withdrawn')),
            onError: failed,
          })
          setAsking(false)
        }}
      />
    </div>
  )
}
