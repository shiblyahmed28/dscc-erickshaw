import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import { useStanding } from '../api/registrationApi'
import type { Registration } from '../types'

/** Suspend or reinstate by hand (``registration.suspend``). */
export function StandingActions({ reg }: { reg: Registration }) {
  const { t } = useTranslation('registration')
  const apiError = useApiError()
  const standing = useStanding(reg.id)
  const [asking, setAsking] = useState(false)
  if (reg.status !== 'ACTIVE' && reg.status !== 'SUSPENDED') return null
  const action = reg.status === 'ACTIVE' ? 'suspend' : 'reinstate'
  return (
    <Can perm="registration.suspend">
      <div className="flex flex-wrap gap-2">
        <Button
          variant={action === 'suspend' ? 'destructive' : 'default'}
          className="min-h-11"
          disabled={standing.isPending}
          onClick={() => setAsking(true)}
        >
          {t(`standing.${action}.button`)}
        </Button>
      </div>
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          destructive={action === 'suspend'}
          title={t(`standing.${action}.title`, { no: reg.registration_no })}
          description={t(`standing.${action}.help`)}
          confirmLabel={t(`standing.${action}.button`)}
          onCancel={() => setAsking(false)}
          onConfirm={(reason) => {
            setAsking(false)
            standing
              .mutateAsync({ action, reason })
              .then(() => toast.success(t(`standing.${action}.done`)))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </Can>
  )
}
