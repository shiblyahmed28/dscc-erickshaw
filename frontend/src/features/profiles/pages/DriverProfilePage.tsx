import { EnforcementHistory } from '@/features/enforcement/components/EnforcementHistory'
import { FileCaseButton } from '@/features/enforcement/components/FileCaseButton'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Timeline } from '@/shared/components/Timeline'
import { Button } from '@/shared/components/ui/button'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { formatDate, formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { fetchCardLink, useDriverSummary, useIssueCard, useTimeline } from '../api/profileApi'
import { Field, PrintStamp, Section } from '../components/parts'
import { ProfileDocuments, ProfilePhoto } from '../components/ProfileDocuments'
import { PersonFacts } from '../components/PersonFacts'
import { ReissueDialog } from '../components/ReissueDialog'
import type { DriverSummary } from '../types'

const rec = (o: unknown) => o as Record<string, unknown>
const CARD_VARIANT: Record<string, ChipVariant> = {
  ACTIVE: 'good',
  NOT_ISSUED: 'neutral',
  LOST: 'warning',
  REVOKED: 'critical',
}

function History({ id }: { id: string }) {
  const { t } = useTranslation('profiles')
  const q = useTimeline({ kind: 'person', id })
  return (
    <Section title={t('sections.history')}>
      <Timeline
        items={q.data?.pages.flatMap((p) => p.items) ?? []}
        hasMore={!!q.hasNextPage}
        loadingMore={q.isFetchingNextPage}
        onLoadMore={() => void q.fetchNextPage()}
      />
    </Section>
  )
}

function CardSection({ s }: { s: DriverSummary }) {
  const { t } = useTranslation('profiles')
  const lang = useLang()
  const apiError = useApiError()
  const issue = useIssueCard(s.person.person_id)
  const [reissue, setReissue] = useState(false)
  const card = s.card
  const issued = card.status === 'ACTIVE'

  const open = async (version?: number) => {
    try {
      const link = await fetchCardLink(s.person.person_id, version)
      window.open(link.url, '_blank', 'noopener')
    } catch (e) {
      toast.error(apiError(e))
    }
  }
  const run = (body: { reason: string; previous_status: 'LOST' | 'REVOKED' }) =>
    issue
      .mutateAsync(body)
      .then(() => toast.success(t('card.issued')))
      .catch((e: unknown) => toast.error(apiError(e)))

  return (
    <Section
      title={t('sections.card')}
      actions={
        <>
          {issued ? (
            <Button size="sm" variant="outline" onClick={() => void open()}>
              {t('card.print')}
            </Button>
          ) : null}
          <Can perm="driver.issue_card">
            {issued ? (
              <Button size="sm" onClick={() => setReissue(true)}>
                {t('card.reissue')}
              </Button>
            ) : (
              <Button
                size="sm"
                disabled={issue.isPending}
                onClick={() => void run({ reason: '', previous_status: 'LOST' })}
              >
                {t('card.issue')}
              </Button>
            )}
          </Can>
        </>
      }
    >
      <p className="m-0 flex flex-wrap items-center gap-2">
        <StatusChip variant={CARD_VARIANT[card.status] ?? 'neutral'}>
          {t(`card.status.${card.status}`)}
        </StatusChip>
        {card.card_no ? <strong>{card.card_no}</strong> : null}
        {card.issued_on ? (
          <span className="text-xs text-muted">{formatDate(card.issued_on, lang)}</span>
        ) : null}
      </p>
      {card.history.length > 1 || (card.history.length === 1 && !issued) ? (
        <ul className="m-0 grid list-none gap-1 p-0 text-sm" aria-label={t('card.history')}>
          {card.history.map((h) => (
            <li key={h.version} className="flex flex-wrap items-center gap-2">
              <span>
                #{formatNumber(h.version, lang)} · {formatDate(h.issued_on, lang)}
              </span>
              <StatusChip variant={CARD_VARIANT[h.status] ?? 'neutral'}>
                {t(`card.status.${h.status}`)}
              </StatusChip>
              {h.status_reason ? (
                <span className="text-xs text-muted">{h.status_reason}</span>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      <ReissueDialog
        open={reissue}
        onCancel={() => setReissue(false)}
        onConfirm={(body) => {
          setReissue(false)
          void run(body)
        }}
      />
    </Section>
  )
}

function Profile({ s }: { s: DriverSummary }) {
  const { t } = useTranslation('profiles')
  const { t: tf } = useTranslation('fleet')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const p = s.person
  const n = (v: number) => formatNumber(v, lang)
  // a driving application has its own section above: not listed twice
  const inLicences = new Set(s.licence_applications.map((a) => a.application_no))
  const otherApplications = s.applications.filter((a) => !inLicences.has(a.application_no))
  return (
    <div className="grid gap-4">
      <PageHeader
        title={pickLang(rec(p), 'name', lang)}
        subtitle={s.driver_no}
        actions={
          <>
            <Button asChild variant="outline" className="print:hidden">
              <Link to={`/persons/${p.person_id}`}>{t('person.identityPage')}</Link>
            </Button>
            <FileCaseButton subject="DRIVER" id={s.driver_profile_id} />
            <Button variant="outline" className="print:hidden" onClick={() => window.print()}>
              {t('print.button')}
            </Button>
          </>
        }
      />
      <PrintStamp />
      <ProfilePhoto fileId={p.photo_file} label={t('person.photo')} />
      <div className="flex flex-wrap items-center gap-2">
        {s.is_owner ? (
          <RecordLink to={`/owners/${p.person_id}`}>
            <StatusChip variant="good">{t('badge.ownerDriver')}</StatusChip>
          </RecordLink>
        ) : null}
      </div>

      {s.licence_applications.length === 0 ? (
        <p role="alert" className="m-0 text-sm font-semibold text-warn">
          {t('driver.noLicenceApplication')}
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title={t('sections.identity')}>
          <PersonFacts p={p} />
        </Section>
        <div className="grid content-start gap-4">
          <CardSection s={s} />
          <Section title={t('sections.training')}>
            <dl className="m-0 grid gap-3 sm:grid-cols-2">
              <Field label={t('driver.bloodGroup')} value={s.blood_group} />
              <Field
                label={t('driver.training')}
                value={t(`driver.trainingStatus.${s.training_status}`, s.training_status)}
              />
            </dl>
          </Section>
          <Section title={t('sections.licenceApplications')}>
            {s.licence_applications.length === 0 ? (
              <p className="m-0 text-sm text-muted">{t('driver.noApplications')}</p>
            ) : (
              <ul className="m-0 grid list-none gap-2 p-0">
                {s.licence_applications.map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center gap-2 text-sm">
                    <Can perm={['page.applications', 'page.approvals']} fallback={a.application_no}>
                      <Link to={`/licence-applications/${a.id}`} className="font-semibold">
                        {a.application_no || ta('list.noNumber')}
                      </Link>
                    </Can>
                    <StatusChip variant="neutral">{ta(`state.${a.state}`, a.state)}</StatusChip>
                    <span className="text-muted">{formatDate(a.submitted_at, lang)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Section>
          {/* X6.3: the DSCC driving licence of the driver */}
          <Section title={t('sections.drivingLicence')}>
            {s.driving_licence ? (
              <>
                <dl className="m-0 grid gap-3 sm:grid-cols-2">
                  <Field
                    label={t('driver.drivingLicenceNo')}
                    value={s.driving_licence.licence_no}
                  />
                  <Field
                    label={t('driver.drivingLicenceExpiry')}
                    value={
                      s.driving_licence.valid_until
                        ? formatDate(s.driving_licence.valid_until, lang)
                        : ''
                    }
                  />
                </dl>
                {s.driving_licence.expired ? (
                  <StatusChip variant="critical">{t('driver.drivingLicenceExpired')}</StatusChip>
                ) : null}
                {s.driving_licence.status === 'SUSPENDED' ? (
                  <StatusChip variant="warning">{t('driver.drivingLicenceSuspended')}</StatusChip>
                ) : null}
              </>
            ) : (
              <p className="m-0 text-sm text-muted-foreground">{t('driver.noDrivingLicence')}</p>
            )}
          </Section>
        </div>
      </div>

      <Section title={t('sections.applications')}>
        {otherApplications.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('applications.none')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-1 p-0">
            {otherApplications.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-2">
                <RecordLink to={a.link} className="font-semibold">
                  {a.application_no || ta('list.noNumber')}
                </RecordLink>
                <StatusChip variant="neutral">{ta(`state.${a.state}`, a.state)}</StatusChip>
                <span className="text-xs text-muted">{formatDate(a.created_at, lang)}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <Section title={t('sections.trainings')}>
        {s.trainings.length === 0 ? (
          <p className="m-0 text-sm text-muted">—</p>
        ) : (
          <ul className="m-0 grid list-none gap-1 p-0">
            {s.trainings.map((x) => (
              <li key={x.id}>
                <strong>{x.course}</strong> · {x.provider} · {formatDate(x.completed_on, lang)}
                {x.certificate_no ? ` · ${x.certificate_no}` : ''}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={t('sections.drives')}>
        {s.vehicles.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('driver.noVehicles')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {s.vehicles.map((v) => (
              <li key={`${v.id}-${v.shift}`} className="flex flex-wrap items-center gap-2">
                <StatusChip variant="neutral">{tf(`shift.${v.shift}`)}</StatusChip>
                <RecordLink to={`/vehicles/${v.id}`} className="font-semibold">
                  {v.chassis_no}
                </RecordLink>
                {v.op_zone ? (
                  <ZoneSwatch
                    colour={v.op_zone.colour_hex}
                    code={v.op_zone.code}
                    className="size-6 text-xs"
                  />
                ) : null}
                {v.driver_is_owner ? (
                  <StatusChip variant="good">{t('badge.ownerDriver')}</StatusChip>
                ) : null}
                <span className="text-xs text-muted">
                  {tf('detail.since', { date: formatDate(v.since, lang) })}
                </span>
              </li>
            ))}
          </ul>
        )}
        {s.hidden_vehicle_count > 0 ? (
          <p className="m-0 text-sm text-muted" data-testid="hidden-vehicles">
            {t('hiddenVehicles', { count: n(s.hidden_vehicle_count) })}
          </p>
        ) : null}
      </Section>

      <Section title={t('sections.documents')}>
        <ProfileDocuments docs={s.documents} />
      </Section>
      <History id={p.person_id} />
      <EnforcementHistory subject={{ person: p.person_id }} />
    </div>
  )
}

export default function DriverProfilePage() {
  const { t } = useTranslation('person')
  const apiError = useApiError()
  const { id } = useParams()
  const q = useDriverSummary(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return (
      <ErrorState
        message={q.isError ? apiError(q.error) : t('detail.notFound')}
        onRetry={() => void q.refetch()}
      />
    )
  return <Profile s={q.data} />
}
