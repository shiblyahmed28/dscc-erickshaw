import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ApplicationCard } from '@/features/citizen/pages/ApplicationsPage'
import { useCitizenMe, useMyActions, useMyApplications } from '@/features/citizen/api/citizenApi'
import { NextStepBox } from '@/features/citizen/components/NextStepBox'
import { OpenBills } from '@/features/citizen/components/OpenBills'
import { useOpenBills } from '@/features/citizen/hooks/useOpenBills'
import { RenewalsDue } from '@/features/citizen/components/RenewalsDue'
import { useRenewalsDue } from '@/features/citizen/hooks/useRenewalsDue'
import { useApiError } from '@/shared/api/useApiError'
import { useActAs } from '@/shared/actAs/useActAs'
import { displayName, useMe } from '@/shared/auth/useMe'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import { NothiCitizenHome } from '@/features/nothi/CitizenHome'
import { PothCitizenHome } from '@/features/poth/CitizenHome'
import { useUiStyle } from '@/shared/style/context'
import { AddContactCard } from '../components/AddContactCard'

/** Protected citizen home: profile prompt, the new-application button and recent applications. */
export default function HomePage() {
  const { style } = useUiStyle()
  if (style === 'poth') return <PothCitizenHome />
  if (style === 'nothi') return <NothiCitizenHome />
  return <ClassicHome />
}

function ClassicHome() {
  const { t } = useTranslation(['auth', 'citizen'])
  const lang = useLang()
  const me = useMe()
  const acting = useActAs('citizen')
  const apiError = useApiError()
  const mine = useCitizenMe()
  const apps = useMyApplications()
  const actions = useMyActions()
  const bills = useOpenBills()
  const renewals = useRenewalsDue()
  if (me.isPending || mine.isPending) return <LoadingState />
  // an account that cannot be read is not an empty one (X11, I-63)
  if (mine.isError)
    return <ErrorState message={apiError(mine.error)} onRetry={() => void mine.refetch()} />
  const name = acting?.name ?? displayName(me.data, lang)
  const complete = Boolean(mine.data?.profile_complete)
  const recent = (apps.data ?? []).slice(0, 3)
  return (
    <div className="grid gap-4">
      <PageHeader title={t('auth:home.welcome', { name })} subtitle={t('auth:home.intro')} />
      <AddContactCard known={mine.data?.profile} />
      {complete ? (
        <Button asChild size="lg" className="min-h-12 w-full">
          <Link to="/apply">{t('citizen:home.newApplication')}</Link>
        </Button>
      ) : (
        <section
          aria-label={t('citizen:home.profileCard')}
          className="grid gap-3 rounded-xl border border-warn bg-warn/10 p-4"
        >
          <p className="m-0 font-semibold">{t('citizen:home.profileCard')}</p>
          <p className="m-0 text-sm">{t('citizen:home.profileHelp')}</p>
          <Button asChild className="min-h-11 justify-self-start">
            <Link to="/profile">{t('citizen:home.completeProfile')}</Link>
          </Button>
        </section>
      )}
      <section aria-label={t('citizen:home.todo')} className="grid gap-2" data-testid="todo-card">
        <h3 className="m-0 text-sm font-semibold">{t('citizen:home.todo')}</h3>
        {(actions.data ?? []).length === 0 ? (
          bills.length + renewals.length === 0 ? (
            <p className="m-0 text-sm text-muted">{t('citizen:home.todoEmpty')}</p>
          ) : null
        ) : (
          <ul className="m-0 grid list-none gap-3 p-0">
            {(actions.data ?? []).map((a) => (
              <li key={a.id} className="grid gap-1">
                <span className="text-sm font-semibold">{a.application_no}</span>
                <NextStepBox step={a.next_step} compact />
              </li>
            ))}
          </ul>
        )}
        <OpenBills bills={bills} />
        <RenewalsDue renewals={renewals} />
      </section>
      <Button asChild variant="outline" className="min-h-12 w-full">
        <Link to="/cases">{t('citizen:cases.title')}</Link>
      </Button>
      <section aria-label={t('citizen:home.recent')} className="grid gap-2">
        <div className="flex items-center justify-between">
          <h3 className="m-0 text-sm font-semibold">{t('citizen:home.recent')}</h3>
          <Link to="/applications" className="min-h-11 content-center text-sm">
            {t('citizen:home.all')}
          </Link>
        </div>
        {recent.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('citizen:applications.empty')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-3 p-0">
            {recent.map((a) => (
              <ApplicationCard key={a.id} a={a} />
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
