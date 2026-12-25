import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { AddContactCard } from '@/apps/citizen/components/AddContactCard'
import { Journey } from '@/features/citizen/components/Journey'
import { NextStepBox } from '@/features/citizen/components/NextStepBox'
import { SERVICE_TILES, useCitizenHome } from '@/features/citizen/hooks/useCitizenHome'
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

/** The citizen home in City File (X12.6): a ticket (the application and the next step the server
 * names), the route line, a three-cell ledger (applications, vehicles, dues) and the services as
 * a numbered list. Same data and links as the classic home. */
export function NothiCitizenHome() {
  const { t } = useTranslation(['citizen', 'licences', 'auth'])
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
    <div className="grid gap-4" data-slot="citizen-home" data-ui-home="nothi">
      <PageHeader title={t('auth:home.welcome', { name })} subtitle={t('auth:home.intro')} />
      <AddContactCard known={mine.data?.profile} />
      <section aria-label={t('citizen:nothi.ticket')} data-testid="todo-card" data-slot="ticket">
        <p className="m-0 text-xs font-bold tracking-wide uppercase">{t('citizen:nothi.ticket')}</p>
        {!complete ? (
          <div className="grid gap-2 pt-2">
            <p className="m-0 font-semibold">{t('citizen:home.profileCard')}</p>
            <p className="m-0 text-sm">{t('citizen:home.profileHelp')}</p>
            <Button asChild className="min-h-11 justify-self-start">
              <Link to="/profile">{t('citizen:home.completeProfile')}</Link>
            </Button>
          </div>
        ) : home.first ? (
          <>
            <p className="m-0 pt-1 text-sm font-semibold" style={{ fontFamily: 'var(--font-num)' }}>
              {home.first.application_no}
            </p>
            <NextStepBox step={home.first.next_step} tone="ticket" />
          </>
        ) : bills.length + renewals.length === 0 ? (
          <p className="m-0 pt-2 text-sm">{t('citizen:poth.nothingNow')}</p>
        ) : null}
        {bills.length + renewals.length > 0 ? (
          <div className="grid gap-3 pt-2">
            <OpenBills bills={bills} />
            <RenewalsDue renewals={renewals} />
          </div>
        ) : null}
        {more.length > 0 ? (
          <ul className="m-0 mt-3 grid list-none gap-2 p-0">
            {more.map((a) => (
              <li key={a.id} className="grid gap-1">
                <span className="text-sm font-semibold">{a.application_no}</span>
                <NextStepBox step={a.next_step} compact />
              </li>
            ))}
          </ul>
        ) : null}
      </section>
      <section aria-label={t('citizen:nothi.route')} data-slot="route" className="grid gap-2">
        <h3 className="m-0 text-base font-semibold">{t('citizen:nothi.route')}</h3>
        {home.app && home.tracker.data ? (
          <Journey steps={home.tracker.data.steps} variant="nothi" />
        ) : (
          <p className="m-0 text-sm text-muted">{t('citizen:poth.journeyNone')}</p>
        )}
      </section>
      <ul className="m-0 grid list-none grid-cols-3 p-0" data-slot="ledger-cells">
        <li>
          <Link to="/applications" className="no-underline">
            <small>{t('citizen:nothi.applications')}</small>
            <b>{formatNumber(home.apps.length, lang)}</b>
          </Link>
        </li>
        <li>
          <Link to="/vehicles" className="no-underline">
            <small>{t('citizen:poth.vehicle')}</small>
            <b>{formatNumber(home.vehicles.data?.length ?? 0, lang)}</b>
          </Link>
        </li>
        <li>
          <Link to="/dues" className="no-underline">
            <small>{t('citizen:poth.dues')}</small>
            <b>{money ? formatMoney(money, lang) : formatNumber(0, lang)}</b>
          </Link>
        </li>
      </ul>
      <section aria-label={t('citizen:home.newApplication')} className="grid gap-2">
        <h3 className="m-0 text-base font-semibold">
          <Link to="/apply" className="text-inherit no-underline">
            {t('citizen:home.newApplication')}
          </Link>
        </h3>
        <ol className="m-0 grid list-none gap-0 p-0" data-slot="numbered-services">
          {SERVICE_TILES.map((s, i) => (
            <li key={s.kind}>
              <Link to={`/apply?kind=${s.kind}`} data-kind={s.kind} className="no-underline">
                <span aria-hidden data-slot="service-no">
                  {formatNumber(i + 1, lang)}
                </span>
                <span>{t(`licences:apps.chooser.cards.${s.card}.title`)}</span>
              </Link>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
