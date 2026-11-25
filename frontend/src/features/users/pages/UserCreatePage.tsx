import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { useCreateUser, useOffices, useOrganisations, useRoles } from '@/features/iam/api/iamApi'
import { TemporaryPasswordDialog } from '@/features/iam/components/TemporaryPasswordDialog'
import { UserForm } from '@/features/iam/components/UserForm'

export default function UserCreatePage() {
  const { t } = useTranslation('iam')
  const navigate = useNavigate()
  const apiError = useApiError()
  const roles = useRoles()
  const offices = useOffices()
  const organisations = useOrganisations()
  const create = useCreateUser()
  const [created, setCreated] = useState<{ id: string; password: string | null } | null>(null)

  if (roles.isLoading || offices.isLoading || organisations.isLoading) return <LoadingState />

  return (
    <div className="grid max-w-3xl gap-4">
      <PageHeader title={t('users.new')} subtitle={t('users.subtitle')} />
      {create.isError ? (
        <p role="alert" className="m-0 rounded-md border border-bad p-3 text-bad">
          {apiError(create.error)}
        </p>
      ) : null}
      <UserForm
        mode="create"
        roles={roles.data ?? []}
        offices={offices.data ?? []}
        organisations={organisations.data ?? []}
        busy={create.isPending}
        onCancel={() => void navigate('/users')}
        onSubmitCreate={(body) =>
          create.mutate(body, {
            onSuccess: (user) =>
              user.temporary_password
                ? setCreated({ id: user.id, password: user.temporary_password })
                : void navigate(`/users/${user.id}`),
          })
        }
      />
      <TemporaryPasswordDialog
        password={created?.password ?? null}
        onClose={() => {
          const id = created?.id
          setCreated(null) // the password is gone for good once the dialog closes
          if (id) void navigate(`/users/${id}`)
        }}
      />
    </div>
  )
}
