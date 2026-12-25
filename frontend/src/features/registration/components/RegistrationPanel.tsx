import { useTranslation } from 'react-i18next'
import { ISSUED_STATES } from '@/features/applications/states'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { useRegistrationById, useRegistrations, useRetryIssuance } from '../api/registrationApi'
import { RegistrationCard } from './RegistrationCard'

interface Props {
  application: { id: string; state: string; type: string; registration_id?: string | null }
}

/** Application detail: the issued registration, or the "issuance not done yet" notice with Retry. */
export function RegistrationPanel({ application: app }: Props) {
  const { t } = useTranslation('registration')
  const apiError = useApiError()
  const issued = ISSUED_STATES.includes(app.state)
  const waiting = app.state === 'REGISTERED' && (app.type === 'NEW' || app.type === 'REGULARISE')
  // a request (transfer, new plate, renewal …) changes a registration another application made
  const own = !app.registration_id
  const made = useRegistrations({ application: app.id }, 1, issued && own)
  const changed = useRegistrationById(app.registration_id, issued)
  const reg = own ? made.data?.results[0] : changed.data
  const retry = useRetryIssuance(app.id)
  if (!issued && !waiting) return null
  return (
    <section
      aria-label={t('panel.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-sm font-semibold">{t('panel.title')}</h3>
      {issued ? (
        made.isLoading || changed.isLoading ? (
          <LoadingState />
        ) : reg ? (
          <RegistrationCard reg={reg} />
        ) : (
          <p className="m-0 text-sm text-muted">{t('panel.noAccess')}</p>
        )
      ) : (
        <>
          <p className="m-0 text-sm">{t('panel.pending')}</p>
          <Can perm="registration.issue_documents">
            <Button
              className="min-h-11 justify-self-start"
              disabled={retry.isPending}
              onClick={() =>
                retry
                  .mutateAsync()
                  .then(() => toast.success(t('panel.retried')))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('panel.retry')}
            </Button>
          </Can>
        </>
      )}
    </section>
  )
}
