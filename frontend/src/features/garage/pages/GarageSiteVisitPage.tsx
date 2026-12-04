import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { AppointmentPanel } from '@/features/appointments/components/AppointmentPanel'
import { ChecklistPanel } from '@/features/checklists/components/ChecklistPanel'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { useGarageSiteVisitList } from '../api/garageSiteVisitApi'

const STATE_VARIANT: Record<string, ChipVariant> = {
  IN_REVIEW: 'warning',
  VERIFICATION: 'warning',
  SITE_VISIT: 'warning',
  AWAITING_DECISION: 'warning',
  LICENCE_FEE_DUE: 'warning',
  ISSUED: 'good',
  REJECTED: 'critical',
  CANCELLED: 'critical',
}

/** The garage inspector's screen (X7.2): the garage and charging applications waiting for the
 * visit to the premises.
 *
 * The visit is booked through the X3.3 appointment panel and the site's checklist is filled
 * through the X3.3 checklist screen (`GARAGE_SITE` and/or `CHARGING_SITE`); the inspector's own
 * decision on the visit is the workflow's task — the same one the CRO reads afterwards.
 *
 * The applicant is shown in full (ADR-X01): nothing is masked on a staff screen. */
export default function GarageSiteVisitPage() {
  const { t } = useTranslation('garage')
  const apiError = useApiError()
  const list = useGarageSiteVisitList()
  const [openId, setOpenId] = useState<string | null>(null)

  return (
    <div className="grid gap-4">
      <PageHeader title={t('siteVisit.title')} subtitle={t('siteVisit.subtitle')} />
      {list.isLoading ? (
        <LoadingState />
      ) : list.isError ? (
        <ErrorState message={apiError(list.error)} onRetry={() => void list.refetch()} />
      ) : (list.data?.rows?.length ?? 0) === 0 ? (
        <EmptyState title={t('siteVisit.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {list.data?.rows.map((row) => (
            <li key={row.id} className="grid gap-2 rounded-xl border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">
                  {row.application_no} · {row.applicant_name}
                </span>
                <StatusChip variant={STATE_VARIANT[row.state] ?? 'neutral'}>{row.state}</StatusChip>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                {row.wants_garage ? (
                  <StatusChip variant="neutral">{t('siteVisit.garage')}</StatusChip>
                ) : null}
                {row.wants_charging ? (
                  <StatusChip variant="neutral">{t('siteVisit.charging')}</StatusChip>
                ) : null}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setOpenId(openId === row.id ? null : row.id)}
                >
                  {t('siteVisit.open')}
                </Button>
                <Can perm="page.applications">
                  <Link
                    to={`/licence-applications/${row.id}`}
                    className="inline-flex min-h-11 content-center underline"
                  >
                    {t('siteVisit.openApplication')}
                  </Link>
                </Can>
              </div>
              {openId === row.id ? <SiteVisitPanel applicationId={row.id} /> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** The visit of one application: when it happens and what the inspector found. */
function SiteVisitPanel({ applicationId }: { applicationId: string }) {
  return (
    <div className="grid gap-3">
      <Can perm="page.appointments">
        <AppointmentPanel applicationId={applicationId} />
      </Can>
      <Can perm="page.checklists">
        <ChecklistPanel applicationId={applicationId} />
      </Can>
    </div>
  )
}
