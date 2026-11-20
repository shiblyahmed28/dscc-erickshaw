import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { usePersonActions, useTraining } from '../api/personApi'

export function TrainingTab({ personId }: { personId: string }) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const apiError = useApiError()
  const rows = useTraining(personId)
  const actions = usePersonActions(personId)
  const [provider, setProvider] = useState('')
  const [course, setCourse] = useState('')
  const [completedOn, setCompletedOn] = useState('')
  const [certificate, setCertificate] = useState('')

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!provider.trim() || !course.trim() || !completedOn) return
    try {
      await actions.addTraining.mutateAsync({
        provider: provider.trim(),
        course: course.trim(),
        completed_on: completedOn,
        ...(certificate.trim() ? { certificate_no: certificate.trim() } : {}),
      })
      await rows.refetch()
      toast.success(t('trainingTab.saved'))
      setProvider('')
      setCourse('')
      setCompletedOn('')
      setCertificate('')
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  return (
    <div className="grid gap-4">
      <Can perm="person.edit">
        <form
          onSubmit={(e) => void submit(e)}
          className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2"
        >
          <TextField
            label={t('trainingTab.provider')}
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            required
          />
          <TextField
            label={t('trainingTab.course')}
            value={course}
            onChange={(e) => setCourse(e.target.value)}
            required
          />
          <TextField
            label={t('trainingTab.completedOn')}
            type="date"
            value={completedOn}
            onChange={(e) => setCompletedOn(e.target.value)}
            required
          />
          <TextField
            label={t('trainingTab.certificate')}
            value={certificate}
            onChange={(e) => setCertificate(e.target.value)}
          />
          <div>
            <Button type="submit" disabled={actions.addTraining.isPending}>
              {t('trainingTab.add')}
            </Button>
          </div>
        </form>
      </Can>
      {rows.data && rows.data.length > 0 ? (
        <ul className="m-0 grid list-none gap-2 p-0">
          {rows.data.map((r) => (
            <li key={r.id} className="rounded-xl border border-line bg-surface p-3">
              <span className="font-semibold">{r.course}</span> · {r.provider} ·{' '}
              {formatDate(r.completed_on, lang)}
              {r.certificate_no ? ` · ${r.certificate_no}` : ''}
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title={t('trainingTab.empty')} />
      )}
    </div>
  )
}
