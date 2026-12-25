import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { useStaffProfile, useUpdateProfile } from '../api/staffProfileApi'
import { AccessSection } from '../components/AccessSection'
import { PhotoSection } from '../components/PhotoSection'
import { StaffProfileForm } from '../components/StaffProfileForm'

/** `/profile`: the signed-in staff member's own profile (contact, address, photo). */
export default function MyProfilePage() {
  const { t } = useTranslation('iam')
  const apiError = useApiError()
  const q = useStaffProfile()
  const update = useUpdateProfile()
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  return (
    <div className="grid gap-4">
      <PageHeader title={t('staff.myTitle')} subtitle={q.data.email} />
      <AccessSection />
      <PhotoSection profile={q.data} />
      <StaffProfileForm
        key={q.dataUpdatedAt}
        profile={q.data}
        admin={false}
        busy={update.isPending}
        error={update.error ? apiError(update.error) : null}
        onSubmit={(changes) =>
          update.mutate(changes, { onSuccess: () => toast.success(t('staff.saved')) })
        }
      />
    </div>
  )
}
