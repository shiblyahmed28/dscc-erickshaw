import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { formatDate, pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { usePerson, usePersonActions } from '../api/personApi'
import { DocumentsTab } from '../components/DocumentsTab'
import { DriverTab } from '../components/DriverTab'
import { MaskedNid } from '../components/MaskedNid'
import { TrainingTab } from '../components/TrainingTab'
import type { NidVerifyStatus, PersonDetail } from '../types'

const VARIANT: Record<NidVerifyStatus, ChipVariant> = {
  UNVERIFIED: 'neutral',
  MANUAL_VERIFIED: 'good',
  API_VERIFIED: 'good',
  FAILED: 'critical',
}

function Row({ label, value }: { label: string; value: string | null | undefined }) {
  if (!value) return null
  return (
    <div className="grid gap-0.5">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="m-0">{value}</dd>
    </div>
  )
}

function Detail({ person }: { person: PersonDetail }) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const apiError = useApiError()
  const actions = usePersonActions(person.id)
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)
  const name = pickLang(person as unknown as Record<string, unknown>, 'name', lang)

  const run = async (fn: () => Promise<unknown>, done: string) => {
    try {
      await fn()
      toast.success(t(done))
    } catch (e) {
      toast.error(apiError(e))
    }
  }

  return (
    <div className="grid gap-4">
      <PageHeader
        title={name}
        subtitle={person.name_en && lang === 'bn' ? person.name_en : ''}
        actions={
          <>
            <Button asChild variant="outline">
              <Link to={person.is_driver && !person.is_owner ? '/drivers' : '/owners'}>
                {t('detail.back')}
              </Link>
            </Button>
            <Can perm="person.edit">
              <Button asChild>
                <Link to={`/persons/${person.id}/edit`}>{t('detail.edit')}</Link>
              </Button>
            </Can>
          </>
        }
      />
      <section
        aria-label={name}
        className="grid gap-4 rounded-xl border border-line bg-surface p-4 lg:grid-cols-[2fr_1fr]"
      >
        <dl className="m-0 grid gap-3 sm:grid-cols-2">
          <div className="grid gap-0.5">
            <dt className="text-xs text-muted">{t('nid.masked')}</dt>
            <dd className="m-0">
              <MaskedNid personId={person.id} masked={person.nid_masked} />
            </dd>
          </div>
          <Row label={t('detail.mobile')} value={digits(person.mobile)} />
          <Row label={t('detail.dob')} value={formatDate(person.date_of_birth, lang)} />
          <Row label={t('detail.email')} value={person.email} />
          <Row label={t('detail.father')} value={person.father_name} />
          <Row label={t('detail.mother')} value={person.mother_name} />
          <Row label={t('detail.spouse')} value={person.spouse_name} />
          <Row label={t('detail.occupation')} value={person.occupation} />
          <Row label={t('detail.address')} value={person.present_address} />
        </dl>
        <div className="grid content-start gap-3">
          <div className="flex flex-wrap gap-2">
            {person.owner_no ? (
              <StatusChip variant="neutral">{`${t('role.owner')} ${digits(person.owner_no)}`}</StatusChip>
            ) : null}
            {person.driver_no ? (
              <StatusChip variant="neutral">{`${t('role.driver')} ${digits(person.driver_no)}`}</StatusChip>
            ) : null}
          </div>
          <div className="grid gap-1">
            <StatusChip variant={VARIANT[person.nid_verify_status]}>
              {t(`status.${person.nid_verify_status}`)}
            </StatusChip>
            {person.nid_verify_mode === 'off' ? (
              <p className="m-0 text-xs text-muted">{t('detail.verifyOff')}</p>
            ) : (
              <Can perm="person.verify_nid">
                <div>
                  <Button
                    size="sm"
                    onClick={() =>
                      void run(() => actions.verifyNid.mutateAsync(), 'detail.verified')
                    }
                    disabled={actions.verifyNid.isPending}
                  >
                    {t('detail.verifyNid')}
                  </Button>
                </div>
              </Can>
            )}
          </div>
          <Can perm="person.edit">
            <div className="flex flex-wrap gap-2">
              {person.is_owner ? null : (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void run(
                      () => actions.profiles.mutateAsync({ owner: true }),
                      'detail.profileSaved',
                    )
                  }
                >
                  {t('detail.makeOwner')}
                </Button>
              )}
              {person.is_driver ? null : (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void run(
                      () => actions.profiles.mutateAsync({ driver: true }),
                      'detail.profileSaved',
                    )
                  }
                >
                  {t('detail.makeDriver')}
                </Button>
              )}
            </div>
          </Can>
        </div>
      </section>

      <Tabs defaultValue="documents">
        <TabsList>
          <TabsTrigger value="documents">{t('detail.tabs.documents')}</TabsTrigger>
          <TabsTrigger value="training">{t('detail.tabs.training')}</TabsTrigger>
          {person.driver_profile ? (
            <TabsTrigger value="driver">{t('detail.tabs.driver')}</TabsTrigger>
          ) : null}
        </TabsList>
        <TabsContent value="documents">
          <DocumentsTab personId={person.id} mode={person.nid_verify_mode} />
        </TabsContent>
        <TabsContent value="training">
          <TrainingTab personId={person.id} />
        </TabsContent>
        {person.driver_profile ? (
          <TabsContent value="driver">
            <DriverTab
              key={person.driver_profile.driver_no}
              personId={person.id}
              profile={person.driver_profile}
            />
          </TabsContent>
        ) : null}
      </Tabs>
    </div>
  )
}

export default function PersonDetailPage() {
  const { t } = useTranslation('person')
  const apiError = useApiError()
  const { id } = useParams()
  const q = usePerson(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data) {
    return (
      <ErrorState
        message={q.isError ? apiError(q.error) : t('detail.notFound')}
        onRetry={() => void q.refetch()}
      />
    )
  }
  return <Detail person={q.data} />
}
