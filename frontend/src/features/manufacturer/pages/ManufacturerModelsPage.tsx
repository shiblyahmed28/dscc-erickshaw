import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type PortalStartKind, usePortalOverview, useStartApplication } from '../api/applicationApi'
import { LicenceBanner } from '../components/LicenceBanner'

const box = 'grid gap-2 rounded-2xl border border-line bg-surface p-4'

/** The company's licence, its models with the quota left, and its applications (X5.3): renew,
 * ask for a new model, or ask for a larger quota. */
export default function ManufacturerModelsPage() {
  const { t } = useTranslation('manufacturer')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const q = usePortalOverview()
  const start = useStartApplication()

  if (q.isPending) return <LoadingState />
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const { licence, models, applications, open_renewal } = q.data
  const n = (v: number) => formatNumber(v, lang)
  const go = (id: string) => void navigate(`/manufacturer/applications/${id}`)
  const apply = (kind: PortalStartKind, modelLicence?: string) =>
    start.mutate(
      { kind, ...(modelLicence ? { model_licence: modelLicence } : {}) },
      { onSuccess: (app) => go(app.id), onError: (e) => toast.error(apiError(e)) },
    )
  const openLink = (id: string) => (
    <Link
      to={`/manufacturer/applications/${id}`}
      className="inline-block min-h-11 content-center underline"
    >
      {t('apply.openApplication')}
    </Link>
  )

  return (
    <div className="grid gap-4">
      <PageHeader title={t('models.title')} subtitle={t('models.subtitle')} />
      <LicenceBanner />

      {licence ? (
        <section className={box} aria-labelledby="company-licence">
          <h2 id="company-licence" className="m-0 text-base font-semibold">
            {t('apply.licence')}
          </h2>
          <p className="m-0">
            <span className="font-mono">{licence.licence_no}</span>
            {licence.valid_until
              ? ` · ${t('apply.validUntil', { date: formatDate(licence.valid_until, lang) })}`
              : ''}
          </p>
          <div>
            <StatusChip variant={licence.valid ? 'good' : 'critical'}>
              {licence.valid ? t('apply.valid') : t('apply.invalid')}
            </StatusChip>
          </div>
          <Can perm="manufacturer.apply">
            <div className="flex flex-wrap gap-2">
              {open_renewal ? (
                openLink(open_renewal)
              ) : (
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={start.isPending}
                  onClick={() => apply('RENEWAL')}
                >
                  {t('apply.renew')}
                </Button>
              )}
              <Button
                className="min-h-11"
                disabled={start.isPending || !licence.valid}
                onClick={() => apply('NEW_MODEL')}
              >
                {t('apply.newModel')}
              </Button>
            </div>
          </Can>
        </section>
      ) : (
        <p className="m-0">{t('apply.noLicence')}</p>
      )}

      {models.length === 0 ? (
        <EmptyState title={t('models.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {models.map((m) => (
            <li key={m.id} className={box} data-testid="model">
              <span className="flex flex-wrap items-center justify-between gap-2">
                <strong>{m.model_name}</strong>
                <span>{t('models.seatsOf', { seats: n(m.seats) })}</span>
              </span>
              {m.licence ? (
                <>
                  <p className="m-0 text-sm">
                    <span className="font-mono">{m.licence.licence_no}</span> ·{' '}
                    {t('apply.quota', {
                      used: n(m.licence.quota_used),
                      total: n(m.licence.quota_total),
                      remaining: n(m.licence.remaining),
                    })}
                  </p>
                  {m.licence.status !== 'ACTIVE' ? (
                    <div>
                      <StatusChip variant="warning">
                        {t(`apply.modelStatus.${m.licence.status}`, {
                          defaultValue: m.licence.status,
                        })}
                      </StatusChip>
                    </div>
                  ) : null}
                  {m.open_application ? (
                    openLink(m.open_application)
                  ) : m.licence.can_increase ? (
                    <Can perm="manufacturer.apply">
                      <Button
                        variant="outline"
                        className="min-h-11 justify-self-start"
                        disabled={start.isPending || !licence?.valid}
                        onClick={() => apply('QUOTA_INCREASE', m.licence?.id)}
                      >
                        {t('apply.increase')}
                      </Button>
                    </Can>
                  ) : null}
                </>
              ) : (
                <p className="m-0 text-sm text-muted">{t('apply.noQuota')}</p>
              )}
            </li>
          ))}
        </ul>
      )}

      <section className="grid gap-2" aria-labelledby="company-applications">
        <h2 id="company-applications" className="m-0 text-base font-semibold">
          {t('apply.applications')}
        </h2>
        {applications.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('apply.noApplications')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {applications.map((a) => (
              <li key={a.id} className={`${box} relative hover:bg-soft`}>
                <Link
                  to={`/manufacturer/applications/${a.id}`}
                  className="inline-block min-h-11 content-center underline after:absolute after:inset-0 after:rounded-xl"
                >
                  {a.model_change
                    ? t(`apply.kind.${a.model_change}`, { defaultValue: a.model_change })
                    : ta(`type.${a.type}`)}
                  {a.model_name ? ` · ${a.model_name}` : ''}
                  {a.application_no ? ` · ${a.application_no}` : ''}
                </Link>
                <span className="text-sm text-muted">
                  {String((lang === 'bn' ? a.state_label.bn : a.state_label.en) ?? '')}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
