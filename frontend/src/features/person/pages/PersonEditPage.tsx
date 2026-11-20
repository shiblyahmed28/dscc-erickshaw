import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { usePerson, useUpdatePerson } from '../api/personApi'
import { PersonForm, type FormResult } from '../components/PersonForm'
import type { PersonDetail } from '../types'

function Editor({ person }: { person: PersonDetail }) {
  const { t } = useTranslation('person')
  const apiError = useApiError()
  const navigate = useNavigate()
  const update = useUpdatePerson(person.id)
  const [error, setError] = useState<string | null>(null)

  const save = async (r: FormResult) => {
    setError(null)
    try {
      await update.mutateAsync({
        ...r.body,
        ...(r.nid ? { nid: r.nid, reason: r.reason ?? '' } : {}),
      })
      toast.success(t('form.updated'))
      void navigate(`/persons/${person.id}`)
    } catch (e) {
      setError(apiError(e))
    }
  }

  return (
    <PersonForm
      mode="edit"
      initial={person}
      submitting={update.isPending}
      error={error}
      onSubmit={(r) => void save(r)}
      onCancel={() => void navigate(`/persons/${person.id}`)}
    />
  )
}

export default function PersonEditPage() {
  const { t } = useTranslation('person')
  const apiError = useApiError()
  const { id } = useParams()
  const q = usePerson(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={q.isError ? apiError(q.error) : t('detail.notFound')} />
  return (
    <div className="grid max-w-4xl gap-4">
      <PageHeader title={t('detail.edit')} />
      <Editor key={q.data.id} person={q.data} />
    </div>
  )
}
