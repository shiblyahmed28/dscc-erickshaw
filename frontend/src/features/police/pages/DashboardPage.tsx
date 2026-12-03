import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { KpiTile } from '@/shared/components/KpiTile'
import { formatDate, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useDashboard } from '../api/policeApi'
import { FITNESS_STATES, type FitnessCounts } from '../types'

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section aria-label={title} className="grid gap-2">
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      {children}
    </section>
  )
}

const GRID = 'grid grid-cols-[repeat(auto-fit,minmax(170px,1fr))] gap-3'

function FitnessLine({ counts }: { counts: FitnessCounts }) {
  const { t } = useTranslation('police')
  const lang = useLang()
  return (
    <span className="flex flex-wrap gap-x-3 gap-y-1">
      {FITNESS_STATES.map((s) => (
        <span key={s} dir="ltr" className="whitespace-nowrap">
          {t(`fitness.${s}`)}: <strong>{formatNumber(counts[s], lang)}</strong>
        </span>
      ))}
    </span>
  )
}

/** `/police/dashboard`: what the division has to do now and where the fleet stands on fitness.
 * Every number is cut by the officer's division scope on the server. */
export default function DashboardPage() {
  const { t } = useTranslation('police')
  const lang = useLang()
  const apiError = useApiError()
  const q = useDashboard()
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const d = q.data
  const n = (v: number) => formatNumber(v, lang)
  const rate = d.inspections.last_30_days.pass_rate
  const scopeNames = d.scope.divisions.map((x) => (lang === 'bn' ? x.name_bn : x.name_en))
  return (
    <div className="grid gap-5">
      <PageHeader title={t('dashboard.title')} />
      <p className="m-0 text-sm text-muted" data-testid="scope-line">
        {d.scope.all
          ? t('dashboard.scopeAll')
          : t('dashboard.scopeSome', { names: scopeNames.join(', ') })}{' '}
        · {formatDate(d.date, lang)}
      </p>

      <Section title={t('dashboard.bookings')}>
        <div className={GRID}>
          <Link to="/police/bookings?status=REQUESTED" className="no-underline">
            <KpiTile
              hero
              label={t('dashboard.waiting')}
              value={n(d.bookings.waiting)}
              delta={t('dashboard.unassigned', { n: n(d.bookings.unassigned) })}
            />
          </Link>
          <KpiTile label={t('dashboard.today')} value={n(d.bookings.today)} />
          <KpiTile label={t('dashboard.next7')} value={n(d.bookings.next_7_days)} />
          <KpiTile
            label={t('dashboard.noShow')}
            value={n(d.bookings.no_show_30_days)}
            deltaTone={d.bookings.no_show_30_days > 0 ? 'down' : 'neutral'}
          />
        </div>
      </Section>

      <Section title={t('dashboard.inspections')}>
        <div className={GRID}>
          <KpiTile label={t('dashboard.open')} value={n(d.inspections.open)} />
          <KpiTile label={t('dashboard.doneToday')} value={n(d.inspections.today)} />
          <KpiTile
            label={t('dashboard.passed30')}
            value={n(d.inspections.last_30_days.pass)}
            deltaTone="up"
          />
          <KpiTile
            label={t('dashboard.failed30')}
            value={n(d.inspections.last_30_days.fail)}
            deltaTone={d.inspections.last_30_days.fail > 0 ? 'down' : 'neutral'}
            delta={
              rate === null
                ? t('dashboard.noRate')
                : t('dashboard.passRate', { pct: n(Math.round(rate * 100)) })
            }
          />
          <Link to="/fitness" className="no-underline">
            <KpiTile
              label={t('dashboard.countersign')}
              value={n(d.countersign_queue.count)}
              delta={
                d.countersign_queue.oldest_since
                  ? t('dashboard.oldest', {
                      date: formatDate(d.countersign_queue.oldest_since, lang),
                    })
                  : undefined
              }
            />
          </Link>
        </div>
      </Section>

      <Section title={t('dashboard.fitness')}>
        <div className={GRID}>
          {FITNESS_STATES.map((s) => (
            <KpiTile
              key={s}
              label={t(`fitness.${s}`)}
              value={n(d.fitness[s])}
              delta={
                s === 'EXPIRING'
                  ? t('dashboard.window', { days: n(d.fitness.window_days) })
                  : s === 'EXPIRED'
                    ? t('dashboard.notLegal')
                    : undefined
              }
              deltaTone={s === 'EXPIRED' && d.fitness.EXPIRED > 0 ? 'down' : 'neutral'}
            />
          ))}
          <KpiTile label={t('dashboard.renewals')} value={n(d.renewals.open)} />
        </div>
        <p className="m-0">
          <Link to="/police/map" className="font-semibold">
            {t('dashboard.openMap')}
          </Link>
        </p>
      </Section>

      <Section title={t('dashboard.byDivision')}>
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full min-w-[640px] border-collapse text-sm">
            <thead>
              <tr className="bg-surface text-start">
                <th scope="col" className="p-2 text-start">
                  {t('dashboard.division')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('dashboard.waiting')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('dashboard.today')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('dashboard.passed30')} / {t('dashboard.failed30')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('dashboard.countersign')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('dashboard.fitness')}
                </th>
              </tr>
            </thead>
            <tbody>
              {d.by_division.map((row) => (
                <tr key={row.id} className="border-t border-line">
                  <th scope="row" className="p-2 text-start font-semibold">
                    {lang === 'bn' ? row.name_bn : row.name_en}
                  </th>
                  <td className="p-2">{n(row.waiting)}</td>
                  <td className="p-2">{n(row.today)}</td>
                  <td className="p-2">
                    {n(row.pass)} / {n(row.fail)}
                  </td>
                  <td className="p-2">{n(row.queue)}</td>
                  <td className="p-2">
                    <FitnessLine counts={row.fitness} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title={t('dashboard.cases')}>
        <div className={GRID}>
          <KpiTile label={t('dashboard.casesToday')} value={n(d.cases.today)} />
          <KpiTile label={t('dashboard.casesMonth')} value={n(d.cases.this_month)} />
          <KpiTile
            label={t('dashboard.unpaidFines')}
            value={formatMoney(d.cases.unpaid_fines, lang)}
          />
          <KpiTile
            label={t('dashboard.accidentsMonth')}
            value={n(d.accidents_this_month)}
            delta={t('dashboard.accidentsOpen', {
              n: n(d.accidents.REPORTED + d.accidents.UNDER_INVESTIGATION),
            })}
          />
        </div>
        <h3 className="m-0 text-sm font-semibold">{t('dashboard.topOffences')}</h3>
        {d.cases.top_offences.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('dashboard.noOffences')}</p>
        ) : (
          <ol className="m-0 grid gap-1 ps-5 text-sm">
            {d.cases.top_offences.map((o) => (
              <li key={o.offence_code}>
                {lang === 'bn' ? o.title_bn : o.title_en}: <strong>{n(o.count)}</strong>
              </li>
            ))}
          </ol>
        )}
      </Section>
    </div>
  )
}
