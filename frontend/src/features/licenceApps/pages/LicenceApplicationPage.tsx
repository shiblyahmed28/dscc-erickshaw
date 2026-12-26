import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { CitizenAppeal } from '@/features/appeals/components/CitizenAppeal'
import { DrivingForm, DrivingSections } from '@/features/driving/components/DrivingForm'
import { GarageForm, GarageSections } from '@/features/garage/components/GarageForm'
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
import { formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useLicenceAppActions, useMyLicenceApp } from '../api/licenceAppApi'
import { NextStepWork } from '@/features/citizen/components/NextStepBox'
import { Tracker } from '@/features/citizen/components/Tracker'
import { AppDocuments } from '../components/AppDocuments'
import { AppHistory } from '../components/AppHistory'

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
  const { t: td } = useTranslation('driving')
  const { t: tg } = useTranslation('garage')
  const manufacturerLabel = useFieldLabel()
  /** The label of a field the server named: the module's own words (X6.1's driving form). */
  const drivingLabel = (path: string) => {
    const field = path.split('.').at(-1) ?? ''
    const key = path.includes('.') ? 'field' : 'section' // a whole section is named alone
    return td(`application.${key}.${field}`, { defaultValue: field })
  }
  /** The same for the garage form (X7.1). */
  const garageLabel = (path: string) => {
    const field = path.split('.').at(-1) ?? ''
    const key = path.includes('.') ? 'field' : 'section' // a whole section is named alone
    return tg(`application.${key}.${field}`, { defaultValue: field })
  }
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
  // X6.1: the driving licence (the learner permit) has its own form
  const driving = app.type === 'DRIVING_LICENCE'
  // X7.1: the garage and charging point licence has its own form
  const garage = app.type === 'GARAGE_LICENCE'
  // X5.3: the licence holder sees a company's model approval here; it is filled in the portal
  const inPortal = app.type === 'MODEL_APPROVAL' && Boolean(app.model_change)
  const canSubmit =
    app.form_open && app.required_documents.every((d) => !d.missing) && unsaved.length === 0
  const label = driving ? drivingLabel : garage ? garageLabel : manufacturerLabel

  return (
    <div className="grid gap-4">
      <PageHeader
        title={ta(`type.${app.type}`)}
        subtitle={app.application_no ? `${t('apps.app.number')}: ${app.application_no}` : undefined}
      />
      {app.application_no ? <Tracker id={app.id} /> : null}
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
            {t('apps.app.licence')}:{' '}
            <span className="font-mono">
              {(app.licences?.length ? app.licences : [app.licence])
                .map((l) => l.licence_no)
                .join(', ')}
            </span>{' '}
            <Link to="/vehicles" className="underline">
              {t('apps.app.openLicences')}
            </Link>
          </p>
        ) : null}
      </section>

      <NextStepWork />
      {(app.state === 'APP_FEE_DUE' || app.state === 'LICENCE_FEE_DUE') && due ? (
        <section className="grid gap-2 rounded-xl border border-warn bg-warn/10 p-4">
          <h2 className="m-0 text-base font-semibold">
            {app.state !== 'LICENCE_FEE_DUE'
              ? t('apps.app.feeTitle')
              : driving
                ? t('apps.app.pay')
                : t('apps.app.licenceFeeTitle')}
          </h2>
          <p className="m-0 text-sm">
            {/* a driving application pays two fees in this state, and the learner one comes before
                any approval (X11, I-43) */}
            {app.state !== 'LICENCE_FEE_DUE'
              ? t(app.type === 'LICENCE_RENEWAL' ? 'apps.app.renewalFeeHelp' : 'apps.app.feeHelp')
              : driving
                ? t('apps.app.drivingFeeHelp')
                : t('apps.app.licenceFeeHelp')}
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

      {driving && app.form_open ? (
        <DrivingForm applicationId={app.id} sections={app.sections} onDirty={onDirty} />
      ) : null}
      {driving && !app.form_open && app.sections.personal ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <DrivingSections sections={app.sections} />
        </section>
      ) : null}

      {/* X7.1: the garage and charging point licence has its own form */}
      {garage && app.form_open ? (
        <GarageForm applicationId={app.id} sections={app.sections} onDirty={onDirty} />
      ) : null}
      {garage && !app.form_open && app.sections.request ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <GarageSections sections={app.sections} />
        </section>
      ) : null}

      {inPortal && app.form_open ? (
        <p role="status" className="m-0 text-sm text-muted">
          {tm('application.inPortal')}
        </p>
      ) : null}

      {app.form_open && !inPortal ? (
        <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
          <h2 className="m-0 text-base font-semibold">{t('apps.app.documents')}</h2>
          {manufacturer || app.required_documents.every((d) => !d.required) ? null : (
            <p className="m-0 text-sm text-muted">{t('apps.app.formHelp')}</p>
          )}
          <AppDocuments
            app={app}
            endpoint="/citizen/files/"
            busy={attach.isPending}
            onUploaded={(key, fileId) =>
              attach.mutate(
                { [key]: [fileId] },
                { onSuccess: () => toast.success(t('apps.app.uploaded')), onError: failed },
              )
            }
          />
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
                  if (!isApiError(e)) {
                    failed(e)
                    return
                  }
                  // the module codes that name the fields they refused (the manufacturer, the
                  // driving and the garage modules all do)
                  const names_own =
                    e.code.startsWith('MFR_') ||
                    e.code.startsWith('DL_') ||
                    e.code.startsWith('GAR_')
                  const data = names_own ? e.data : undefined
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

      <AppHistory app={app} />

      {/* X9.1 H.4 (5): a rejected licence application is appealed from the portal too, like any
      other rejection (ADR-X74) */}
      {app.state === 'REJECTED' || app.state === 'APPEALED' ? (
        <CitizenAppeal applicationId={app.id} />
      ) : null}

      {app.can_withdraw && !inPortal ? (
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
