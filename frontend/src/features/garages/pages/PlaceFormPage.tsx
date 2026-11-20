import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { usePlace, usePlaceActions } from '../api/placeApi'
import { PlaceForm } from '../components/PlaceForm'
import { KIND_ROUTE, type Place, type PlaceKind, type PlaceStatus } from '../types'

const STATUSES: PlaceStatus[] = ['PENDING', 'APPROVED', 'SUSPENDED', 'CLOSED']

function StatusPanel({ kind, place }: { kind: PlaceKind; place: Place }) {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const actions = usePlaceActions(kind)
  const [status, setStatus] = useState<PlaceStatus>(place.status)
  const [reason, setReason] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const run = async () => {
    setMessage(null)
    try {
      await actions.setStatus.mutateAsync({ id: place.id, status, reason })
      toast.success(t('place.saved'))
      setReason('')
    } catch (e) {
      setMessage(apiError(e))
    }
  }
  return (
    <section
      aria-label={t('place.status')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[1fr_2fr_auto]"
    >
      <Field label={t('place.status')}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={status}
            onChange={(e) => setStatus(e.target.value as PlaceStatus)}
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {t(`garages.status.${s}`)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <TextField
        label={t('place.statusReason')}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
      />
      <div className="self-end">
        <Button
          onClick={() => void run()}
          disabled={status === place.status || actions.setStatus.isPending}
        >
          {t('place.setStatus')}
        </Button>
      </div>
      {message ? (
        <p role="alert" className="m-0 text-sm text-bad sm:col-span-3">
          {message}
        </p>
      ) : null}
    </section>
  )
}

/** Create (no id in the URL) or edit one garage / charging point / parking area. */
export function PlaceFormPage({ kind }: { kind: PlaceKind }) {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const navigate = useNavigate()
  const { id } = useParams()
  const place = usePlace(kind, id)
  const actions = usePlaceActions(kind)
  const [error, setError] = useState<string | null>(null)
  const back = `/${KIND_ROUTE[kind]}`

  if (id && place.isLoading) return <LoadingState />
  if (id && !place.data)
    return <ErrorState message={place.isError ? apiError(place.error) : t('detail.notFound')} />

  const save = (body: Parameters<typeof actions.create.mutateAsync>[0]) => {
    setError(null)
    const run = id ? actions.update.mutateAsync({ id, body }) : actions.create.mutateAsync(body)
    run
      .then(() => {
        toast.success(t('place.saved'))
        void navigate(back)
      })
      .catch((e: unknown) => setError(apiError(e)))
  }

  return (
    <div className="grid max-w-4xl gap-4">
      <PageHeader title={id ? t('place.editTitle') : t(`place.newTitle.${kind}`)} />
      {id && place.data ? (
        <Can perm="garage.manage">
          <StatusPanel kind={kind} place={place.data} />
        </Can>
      ) : null}
      <PlaceForm
        key={place.data?.id ?? 'new'}
        kind={kind}
        {...(place.data ? { initial: place.data } : {})}
        submitting={actions.create.isPending || actions.update.isPending}
        error={error}
        onSubmit={(b) => save(b as Parameters<typeof actions.create.mutateAsync>[0])}
        onCancel={() => void navigate(back)}
      />
    </div>
  )
}
