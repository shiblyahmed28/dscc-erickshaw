import { EnforcementHistory } from '@/features/enforcement/components/EnforcementHistory'
import { FileCaseButton } from '@/features/enforcement/components/FileCaseButton'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Timeline } from '@/shared/components/Timeline'
import { Button } from '@/shared/components/ui/button'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { formatDate, formatMoney, formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useOwnerSummary, useTimeline } from '../api/profileApi'
import { NidMeter } from '../components/NidMeter'
import { ProfileDocuments, ProfilePhoto } from '../components/ProfileDocuments'
import { PrintStamp, Section } from '../components/parts'
import { PersonFacts } from '../components/PersonFacts'
import type { OwnerSummary, ProfileRenewal } from '../types'

const rec = (o: unknown) => o as Record<string, unknown>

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

function Profile({ s }: { s: OwnerSummary }) {
  const { t } = useTranslation('profiles')
  const { t: ta } = useTranslation('applications')
  const { t: tf } = useTranslation('fleet')
  const lang = useLang()
  const p = s.person
  const n = (v: number) => formatNumber(v, lang)
  return (
    <div className="grid gap-4">
      <PageHeader
        title={pickLang(rec(p), 'name', lang)}
        subtitle={p.owner_no ?? ''}
        actions={
          <>
            <Button asChild variant="outline" className="print:hidden">
              <Link to={`/persons/${p.person_id}`}>{t('person.identityPage')}</Link>
            </Button>
            <FileCaseButton subject="OWNER" id={p.person_id} />
            <Button variant="outline" className="print:hidden" onClick={() => window.print()}>
              {t('print.button')}
            </Button>
          </>
        }
      />
      <PrintStamp />
      <ProfilePhoto fileId={p.photo_file} label={t('person.photo')} />
      <div className="flex flex-wrap items-center gap-2">
        {s.is_driver ? (
          <RecordLink to={`/drivers/${p.person_id}`}>
            <StatusChip variant="good">{t('badge.ownerDriver')}</StatusChip>
          </RecordLink>
        ) : null}
        {s.garages.length > 0 ? (
          <StatusChip variant="neutral">{t('badge.ownsGarage')}</StatusChip>
        ) : null}
        {s.over_limit_flag ? (
          <StatusChip variant="critical">{t('badge.overLimit')}</StatusChip>
        ) : null}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title={t('sections.identity')}>
          <PersonFacts p={p} family={false} />
        </Section>
        <Section title={t('meter.title')}>
          {s.nid_meter ? (
            <NidMeter meter={s.nid_meter} />
          ) : (
            <p className="m-0 text-sm">{t('meter.notCheckable')}</p>
          )}
          <p className="m-0 text-xs text-muted">{t('meter.help')}</p>
        </Section>
      </div>

      <Section title={t('sections.vehicles')}>
        {s.vehicles.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('owner.noVehicles')}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="text-start text-xs text-muted">
                  <th className="py-1 pe-3 text-start font-medium">{tf('detail.chassis')}</th>
                  <th className="py-1 pe-3 text-start font-medium">{tf('detail.motor')}</th>
                  <th className="py-1 pe-3 text-start font-medium">{tf('detail.capacity')}</th>
                  <th className="py-1 pe-3 text-start font-medium">{tf('detail.zone')}</th>
                  <th className="py-1 text-start font-medium">{t('owner.status')}</th>
                </tr>
              </thead>
              <tbody>
                {s.vehicles.map((v) => (
                  <tr key={v.id} className="border-t border-line">
                    <td className="py-1.5 pe-3">
                      <RecordLink to={`/vehicles/${v.id}`} className="font-semibold">
                        {v.chassis_no}
                      </RecordLink>
                    </td>
                    <td className="py-1.5 pe-3">{v.motor_no}</td>
                    <td className="py-1.5 pe-3">{n(v.passenger_capacity)}</td>
                    <td className="py-1.5 pe-3">
                      {v.op_zone ? (
                        <ZoneSwatch
                          colour={v.op_zone.colour_hex}
                          code={v.op_zone.code}
                          className="size-6 text-xs"
                        />
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-1.5">
                      <StatusChip variant="neutral">{tf(`vehicles.status.${v.status}`)}</StatusChip>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {s.hidden_vehicle_count > 0 ? (
          <p className="m-0 text-sm text-muted" data-testid="hidden-vehicles">
            {t('hiddenVehicles', { count: n(s.hidden_vehicle_count) })}
          </p>
        ) : null}
      </Section>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title={t('sections.garagesOwned')}>
          {s.garages.length === 0 ? (
            <p className="m-0 text-sm text-muted">—</p>
          ) : (
            <ul className="m-0 grid list-none gap-1 p-0">
              {s.garages.map((g) => (
                <li key={g.id}>
                  <strong>{g.garage_no}</strong> · {pickLang(rec(g), 'name', lang)} ·{' '}
                  {tf('detail.ward', { n: n(g.ward_number) })}
                </li>
              ))}
            </ul>
          )}
        </Section>
        <Section title={t('sections.driversEmployed')}>
          {s.drivers.length === 0 ? (
            <p className="m-0 text-sm text-muted">—</p>
          ) : (
            <ul className="m-0 grid list-none gap-1 p-0">
              {s.drivers.map((d) => (
                <li
                  key={`${d.vehicle_id}-${d.shift}`}
                  className="flex flex-wrap items-center gap-2"
                >
                  <StatusChip variant="neutral">{tf(`shift.${d.shift}`)}</StatusChip>
                  {d.has_driver_profile ? (
                    <RecordLink to={`/drivers/${d.person_id}`} className="font-semibold">
                      {pickLang(rec(d), 'name', lang)}
                    </RecordLink>
                  ) : (
                    <span className="font-semibold">{pickLang(rec(d), 'name', lang)}</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>

      <Section title={t('sections.applications')}>
        {s.applications.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('applications.none')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-1 p-0">
            {s.applications.map((a) => (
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
      <OwnerRenewals rows={s.renewals ?? []} />
      <OwnerDues
        totals={
          s.totals as { dues?: { open_invoices: number; arrears: string; overdue: string } } | null
        }
      />
      <Can perm={['page.owners', 'page.drivers']}>
        <Section title={t('sections.documents')}>
          <ProfileDocuments docs={s.documents} />
        </Section>
        <History id={p.person_id} />
      </Can>
      <EnforcementHistory subject={{ person: p.person_id }} />
    </div>
  )
}

/** The yearly renewal requests billed to this owner (their ``REN-`` numbers). */
function OwnerRenewals({ rows }: { rows: ProfileRenewal[] }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  if (rows.length === 0) return null
  return (
    <Section title={t('cycle.requests')}>
      <ul className="m-0 grid list-none gap-1 p-0 text-sm" aria-label={t('cycle.requests')}>
        {rows.map((r) => (
          <li key={r.request_no} className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs">{r.request_no}</span>
            <RecordLink to={`/vehicles/${r.vehicle_id}`} dir="ltr">
              {r.registration_no}
            </RecordLink>
            <span className="text-muted">
              {formatDate(r.period_start, lang)} – {formatDate(r.period_end, lang)}
            </span>
            <span>{t(`cycle.status.${r.status}`)}</span>
          </li>
        ))}
      </ul>
    </Section>
  )
}

function OwnerDues({
  totals,
}: {
  totals: { dues?: { open_invoices: number; arrears: string; overdue: string } } | null
}) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const d = totals?.dues
  return (
    <Section title={t('dues.title')}>
      {d ? (
        <p className="m-0 text-sm">
          {t('dues.openCount', { count: formatNumber(d.open_invoices, lang) })} ·{' '}
          {t('dues.arrears')}:{' '}
          <strong className={Number(d.arrears) > 0 ? 'text-bad' : ''}>
            {formatMoney(d.arrears, lang)}
          </strong>{' '}
          · {t('dues.overdue')}: {formatMoney(d.overdue, lang)}
        </p>
      ) : (
        <p className="m-0 text-sm text-muted">{t('dues.none')}</p>
      )}
    </Section>
  )
}

export default function OwnerProfilePage() {
  const { t } = useTranslation('person')
  const apiError = useApiError()
  const { id } = useParams()
  const q = useOwnerSummary(id)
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
