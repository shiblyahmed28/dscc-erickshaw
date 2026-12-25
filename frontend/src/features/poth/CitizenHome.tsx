import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import photo from '@/assets/erickshaw.webp'
import { AddContactCard } from '@/apps/citizen/components/AddContactCard'
import { Journey } from '@/features/citizen/components/Journey'
import { NextStepBox } from '@/features/citizen/components/NextStepBox'
import { dayPart, SERVICE_TILES, useCitizenHome } from '@/features/citizen/hooks/useCitizenHome'
import { OpenBills } from '@/features/citizen/components/OpenBills'
import { useOpenBills } from '@/features/citizen/hooks/useOpenBills'
import { RenewalsDue } from '@/features/citizen/components/RenewalsDue'
import { useRenewalsDue } from '@/features/citizen/hooks/useRenewalsDue'
import { useCitizenMe } from '@/features/citizen/api/citizenApi'
import { useApiError } from '@/shared/api/useApiError'
import { useActAs } from '@/shared/actAs/useActAs'
import { displayName, useMe } from '@/shared/auth/useMe'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/** The citizen home in Path (X12.6): a greeting, the yellow "এখন আপনার কাজ" card (the next action
 * the server names, one button), the journey of that application as a vertical line, a photo,
 * small cards for the vehicle, dues and cases, and the four new-application tiles. The data and
 * the links are the classic home's. */
export function PothCitizenHome() {
  const { t } = useTranslation(['citizen', 'dashboard', 'licences', 'auth'])
  const lang = useLang()
  const me = useMe()
  const acting = useActAs('citizen')
  const apiError = useApiError()
  const mine = useCitizenMe()
  const home = useCitizenHome()
  const bills = useOpenBills()
  const renewals = useRenewalsDue()
  if (me.isPending || mine.isPending) return <LoadingState />
  // an account that cannot be read is not an empty one (X11, I-63)
  if (mine.isError)
    return <ErrorState message={apiError(mine.error)} onRetry={() => void mine.refetch()} />
  const complete = Boolean(mine.data?.profile_complete)
  const name = acting?.name ?? displayName(me.data, lang)
  const money = home.dues.data?.summary.open_total
  const more = home.todo.slice(1)
  return (
    <div className="grid gap-4" data-slot="citizen-home" data-ui-home="poth">
      <PageHeader
        title={t('dashboard:poth.greeting.' + dayPart(), { name })}
        subtitle={t('auth:home.intro')}
      />
      <AddContactCard known={mine.data?.profile} />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="grid content-start gap-4">
          <section aria-label={t('citizen:poth.now')} data-testid="todo-card" data-slot="now-card">
            <p className="m-0 px-4 pt-3 text-xs font-bold tracking-wide uppercase">
              {t('citizen:poth.now')}
            </p>
            {!complete ? (
              <div className="grid gap-2 p-4">
                <p className="m-0 font-semibold">{t('citizen:home.profileCard')}</p>
                <p className="m-0 text-sm">{t('citizen:home.profileHelp')}</p>
                <Button asChild className="min-h-11 justify-self-start">
                  <Link to="/profile">{t('citizen:home.completeProfile')}</Link>
                </Button>
              </div>
            ) : home.first ? (
              <>
                <p className="m-0 px-4 text-sm font-semibold">{home.first.application_no}</p>
                <NextStepBox step={home.first.next_step} tone="now" />
              </>
            ) : bills.length + renewals.length === 0 ? (
              <p className="m-0 p-4 text-sm">{t('citizen:poth.nothingNow')}</p>
            ) : null}
            {bills.length + renewals.length > 0 ? (
              <div className="grid gap-3 p-4">
                <OpenBills bills={bills} />
                <RenewalsDue renewals={renewals} />
              </div>
            ) : null}
          </section>
          {more.length > 0 ? (
            <section aria-label={t('citizen:poth.more')} className="grid gap-2">
              <h3 className="m-0 text-sm font-semibold">{t('citizen:poth.more')}</h3>
              <ul className="m-0 grid list-none gap-3 p-0">
                {more.map((a) => (
                  <li key={a.id} className="grid gap-1">
                    <span className="text-sm font-semibold">{a.application_no}</span>
                    <NextStepBox step={a.next_step} compact />
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          <section
            aria-label={t('citizen:poth.journey')}
            className="grid gap-2 rounded-[var(--radius)] border border-line bg-surface p-4"
            data-slot="journey-card"
          >
            <h3 className="m-0 text-base font-semibold">{t('citizen:poth.journey')}</h3>
            {home.app && home.tracker.data ? (
              <>
                <p className="m-0 text-sm text-muted">{home.app.application_no}</p>
                <Journey steps={home.tracker.data.steps} variant="poth" />
                <Link
                  to={`/applications/${home.app.id}`}
                  className="min-h-11 content-center text-sm"
                >
                  {t('citizen:poth.openApplication')}
                </Link>
              </>
            ) : (
              <p className="m-0 text-sm text-muted">{t('citizen:poth.journeyNone')}</p>
            )}
          </section>
        </div>
        <div className="grid content-start gap-4">
          <div data-slot="photo-panel" aria-hidden className="grid place-items-end">
            <img src={photo} alt="" width={720} height={960} loading="lazy" decoding="async" />
          </div>
          <ul className="m-0 grid list-none grid-cols-3 gap-2 p-0" data-slot="small-cards">
            <li>
              <Link to="/vehicles" data-slot="small-card" className="no-underline">
                <small>{t('citizen:poth.vehicle')}</small>
                <b>{formatNumber(home.vehicles.data?.length ?? 0, lang)}</b>
              </Link>
            </li>
            <li>
              <Link to="/cases" data-slot="small-card" className="no-underline">
                <small>{t('citizen:cases.title')}</small>
                <b>{formatNumber(home.cases.data?.length ?? 0, lang)}</b>
              </Link>
            </li>
            <li>
              <Link to="/dues" data-slot="small-card" className="no-underline">
                <small>{t('citizen:poth.dues')}</small>
                <b>{money ? formatMoney(money, lang) : formatNumber(0, lang)}</b>
              </Link>
            </li>
          </ul>
        </div>
      </div>
      <section aria-label={t('citizen:home.newApplication')} className="grid gap-2">
        <div className="flex items-center justify-between">
          <h3 className="m-0 text-base font-semibold">
            <Link to="/apply" className="text-inherit no-underline">
              {t('citizen:home.newApplication')}
            </Link>
          </h3>
          <Link to="/applications" className="min-h-11 content-center text-sm">
            {t('citizen:home.all')}
          </Link>
        </div>
        <ul
          className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2 lg:grid-cols-4"
          data-slot="service-tiles"
        >
          {SERVICE_TILES.map((s, i) => (
            <li key={s.kind}>
              <Link
                to={`/apply?kind=${s.kind}`}
                data-slot="service-tile"
                data-kind={s.kind}
                className="no-underline"
              >
                <i aria-hidden data-slot="line-dot" style={{ background: `var(--z${i + 1})` }} />
                <span>{t(`licences:apps.chooser.cards.${s.card}.title`)}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
