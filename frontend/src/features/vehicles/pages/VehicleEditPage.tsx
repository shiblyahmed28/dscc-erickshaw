import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { useUpdateVehicle, useVehicle } from '../api/vehicleApi'
import { VehicleForm } from '../components/VehicleForm'
import type { VehicleDetail } from '../types'

function Editor({ vehicle }: { vehicle: VehicleDetail }) {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const navigate = useNavigate()
  const update = useUpdateVehicle(vehicle.id)
  const [error, setError] = useState<string | null>(null)
  return (
    <VehicleForm
      mode="edit"
      initial={vehicle}
      submitting={update.isPending}
      error={error}
      onCancel={() => void navigate(`/vehicles/${vehicle.id}`)}
      onSubmit={(body, reason) => {
        setError(null)
        update
          .mutateAsync({ ...body, ...(reason ? { reason } : {}) })
          .then(() => {
            toast.success(t('form.updated'))
            void navigate(`/vehicles/${vehicle.id}`)
          })
          .catch((e: unknown) => setError(apiError(e)))
      }}
    />
  )
}

export default function VehicleEditPage() {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const { id } = useParams()
  const q = useVehicle(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={q.isError ? apiError(q.error) : t('detail.notFound')} />
  return (
    <div className="grid max-w-4xl gap-4">
      <PageHeader title={t('form.editTitle')} />
      <Editor key={q.data.id} vehicle={q.data} />
    </div>
  )
}
