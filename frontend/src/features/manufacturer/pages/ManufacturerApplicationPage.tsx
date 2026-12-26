import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams, useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { AppDocuments } from '@/features/licenceApps/components/AppDocuments'
import { AppHistory } from '@/features/licenceApps/components/AppHistory'
import { FormTargetContext, PORTAL_TARGET } from '@/features/manufacturing/api/manufacturingApi'
import { ModelPart, QuotaPart } from '@/features/manufacturing/components/ManufacturerForm'
import { ManufacturerSections } from '@/features/manufacturing/components/ManufacturerSections'
import { useFieldLabel } from '@/features/manufacturing/useFieldLabel'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { usePayChannels, usePortalActions, usePortalApplication } from '../api/applicationApi'

const OUTCOMES = new Set(['INITIATED', 'PENDING', 'FAILED', 'CANCELLED'])

/** One application of the company (X5.3): pay the fee, fill the model or quota part, add the
 * papers, submit, and follow it. */
export default function ManufacturerApplicationPage() {
  const { t } = useTranslation('manufacturer')
  const { t: tl } = useTranslation('licences')
  const { t: ta } = useTranslation('applications')
  const { t: tf } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const label = useFieldLabel()
  const mayApply = useAccess().has('manufacturer.apply')
  const { id = '' } = useParams()
  const q = usePortalApplication(id)
  const [params] = useSearchParams()
  const { attach, submit, withdraw, pay } = usePortalActions(id)
  const due = q.data?.invoices.find((i) => i.status === 'UNPAID' || i.status === 'PARTIAL')
  const channels = usePayChannels(Boolean(due) && mayApply)
  const [asking, setAsking] = useState(false)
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
  // back from the provider: how that try ended, while the fee is still open
  const tried = due?.last_payment
  const outcome =
    tried && tried.payment_no === params.get('payment') && OUTCOMES.has(tried.status)
      ? tried.status
      : ''
  const pick = (v: { bn: string; en: string }) => (lang === 'bn' ? v.bn : v.en || v.bn)
  const failed = (e: unknown) => toast.error(apiError(e))
  const open = app.form_open && mayApply
  const part = app.model_change === 'QUOTA_INCREASE' ? 'quota' : 'model'
  const target = app.company?.target
  const section = app.sections[part]
  const canSubmit = app.required_documents.every((d) => !d.missing) && unsaved.length === 0
  const kind = app.model_change ? t(`apply.kind.${app.model_change}`) : ta(`type.${app.type}`)

  return (
    <div className="grid gap-4">
      <PageHeader
        title={kind}
        subtitle={
          app.application_no ? `${tl('apps.app.number')}: ${app.application_no}` : undefined
        }
      />
      <p className="m-0">
        <Link to="/manufacturer/models" className="inline-block min-h-11 content-center underline">
          {t('apply.back')}
        </Link>
      </p>
      <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <div>
          <StatusChip variant={app.state === 'ISSUED' ? 'good' : 'neutral'}>
            {pick(app.state_label)}
          </StatusChip>
        </div>
        <p className="m-0">
          <span className="text-sm text-muted">{tl('apps.app.next')}: </span>
          {pick(app.next_action)}
        </p>
        {target ? (
          <p className="m-0">
            {pick(target.model)} · <span className="font-mono">{target.licence_no}</span> ·{' '}
            {t('apply.quotaNow', {
              used: formatNumber(target.quota_used, lang),
              total: formatNumber(target.quota_total, lang),
            })}
          </p>
        ) : null}
        {app.type === 'LICENCE_RENEWAL' && app.licence ? (
          <p className="m-0">
            {tl('apps.review.renews')}: <span className="font-mono">{app.licence.licence_no}</span>
            {app.licence.valid_until ? ` · ${formatDate(app.licence.valid_until, lang)}` : ''}
          </p>
        ) : null}
        {app.state === 'ISSUED' && app.licence && app.type !== 'LICENCE_RENEWAL' ? (
          <p className="m-0">
            {tl('apps.app.licence')}: <span className="font-mono">{app.licence.licence_no}</span>
          </p>
        ) : null}
      </section>

      {due ? (
        <section className="grid gap-2 rounded-xl border border-warn bg-warn/10 p-4">
          <h2 className="m-0 text-base font-semibold">{tl('apps.app.feeTitle')}</h2>
          <p className="m-0">
            {due.invoice_no} · {formatMoney(due.total, lang)}
          </p>
          {outcome ? (
            <p role="status" className="m-0 text-sm">
              <strong>{tf(`pay.return.${outcome}.title`)}</strong>{' '}
              {tf(`pay.return.${outcome}.text`)}{' '}
              <span className="font-mono">{tried?.payment_no}</span>
            </p>
          ) : null}
          <Can perm="manufacturer.apply">
            <div className="flex flex-wrap gap-2">
              {(channels.data?.channels ?? []).map((c) => (
                <Button
                  key={c.code}
                  className="min-h-11"
                  disabled={pay.isPending}
                  onClick={() =>
                    pay.mutate(c.code, {
                      onSuccess: (p) => {
                        if (p.redirect_url) window.location.assign(p.redirect_url)
                        else toast.info(p.instructions)
                      },
                      onError: failed,
                    })
                  }
                >
                  {t('apply.payWith', { channel: lang === 'bn' ? c.name_bn : c.name_en })}
                </Button>
              ))}
            </div>
          </Can>
        </section>
      ) : null}

      {open && app.model_change ? (
        <FormTargetContext.Provider value={PORTAL_TARGET}>
          {part === 'model' ? (
            <ModelPart applicationId={app.id} onDirty={onDirty} {...(section ? { section } : {})} />
          ) : (
            <QuotaPart applicationId={app.id} onDirty={onDirty} {...(section ? { section } : {})} />
          )}
        </FormTargetContext.Provider>
      ) : section ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <ManufacturerSections sections={app.sections} />
        </section>
      ) : null}

      {open ? (
        <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
          <h2 className="m-0 text-base font-semibold">{tl('apps.app.documents')}</h2>
          <AppDocuments
            app={app}
            busy={attach.isPending}
            onUploaded={(key, fileId) =>
              attach.mutate(
                { [key]: [fileId] },
                { onSuccess: () => toast.success(tl('apps.app.uploaded')), onError: failed },
              )
            }
          />
          {unsaved.length > 0 ? (
            <p role="status" className="m-0 text-sm text-warn">
              {t('application.saveFirst')}: {unsaved.map(label).join(', ')}
            </p>
          ) : null}
          {wrong.length > 0 ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {t('application.check')}: {wrong.map(label).join(', ')}
            </p>
          ) : null}
          <Button
            className="min-h-11 justify-self-start"
            disabled={!canSubmit || submit.isPending}
            onClick={() => {
              setWrong([])
              submit.mutate(undefined, {
                onSuccess: () => toast.success(tl('apps.app.submitted')),
                onError: (e) => {
                  const data = isApiError(e) ? e.data : undefined
                  const names = data?.fields ?? data?.sections
                  if (Array.isArray(names)) setWrong(names.map(String))
                  failed(e)
                },
              })
            }}
          >
            {tl('apps.app.submit')}
          </Button>
        </section>
      ) : null}

      <AppHistory app={app} />

      {app.can_withdraw && mayApply ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          disabled={withdraw.isPending}
          onClick={() => setAsking(true)}
        >
          {tl('apps.app.withdraw')}
        </Button>
      ) : null}
      <ConfirmDialog
        open={asking}
        title={tl('apps.app.withdraw')}
        description={tl('apps.app.withdrawHelp')}
        requireReason
        destructive
        onCancel={() => setAsking(false)}
        onConfirm={(reason) => {
          withdraw.mutate(reason, {
            onSuccess: () => toast.success(tl('apps.app.withdrawn')),
            onError: failed,
          })
          setAsking(false)
        }}
      />
    </div>
  )
}
