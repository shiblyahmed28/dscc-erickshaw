import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { useApplicationOptions } from '@/features/appointments/api/appointmentApi'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { Button } from '@/shared/components/ui/button'
import { type ChecklistKind, useRuns, useStartRun } from '../api/checklistApi'

/** The checklists of one licence application (X3.3). */
export function ChecklistPanel({
  applicationId,
  closed = [],
}: {
  applicationId: string
  /** Kinds that cannot be started now (the exam after a pass, or during the wait). */
  closed?: ChecklistKind[]
}) {
  const { t } = useTranslation('appointments')
  const apiError = useApiError()
  const navigate = useNavigate()
  const runs = useRuns(applicationId)
  const options = useApplicationOptions(applicationId)
  const start = useStartRun()
  const kinds = (options.data?.checklist_kinds ?? []) as ChecklistKind[]
  const drafts = new Set(
    (runs.data ?? []).filter((r) => r.status === 'DRAFT').map((r) => r.kind as ChecklistKind),
  )

  return (
    <section className="grid gap-2" aria-labelledby={`checklists-${applicationId}`}>
      <h2 id={`checklists-${applicationId}`} className="m-0 text-base font-semibold">
        {t('checklist.panel')}
      </h2>
      {runs.data && runs.data.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('checklist.none')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {(runs.data ?? []).map((r) => (
            <li key={r.id}>
              <Link
                to={`/checklists/runs/${r.id}`}
                className="inline-block min-h-11 content-center underline"
              >
                {t(`checklist.kind.${r.kind as ChecklistKind}`)}
              </Link>{' '}
              <span className="text-sm text-muted">
                {t(`checklist.status.${r.status ?? 'DRAFT'}`)}
                {r.result ? ` · ${t(`checklist.result.${r.result}`)}` : ''}
              </span>
            </li>
          ))}
        </ul>
      )}
      <Can perm="checklist.fill">
        {options.data?.open ? (
          <div className="flex flex-wrap gap-2">
            {kinds
              .filter((k) => !drafts.has(k) && !closed.includes(k))
              .map((kind) => (
                <Button
                  key={kind}
                  variant="outline"
                  className="min-h-11"
                  disabled={start.isPending}
                  onClick={() =>
                    start.mutate(
                      { application: applicationId, kind },
                      {
                        onSuccess: (run) => void navigate(`/checklists/runs/${run.id}`),
                        onError: (e) => toast.error(apiError(e)),
                      },
                    )
                  }
                >
                  {t('checklist.start', { kind: t(`checklist.kind.${kind}`) })}
                </Button>
              ))}
          </div>
        ) : null}
      </Can>
    </section>
  )
}
