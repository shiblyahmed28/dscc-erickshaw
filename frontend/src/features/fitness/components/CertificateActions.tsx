import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import { certificatePdf, useCertificateAction } from '../api/fitnessApi'
import type { Certificate } from '../types'

/** PDF for everyone; countersign / refuse (pending) and revoke (valid) for the Traffic Division. */
export function CertificateActions({
  cert,
  hideCountersign = false,
}: {
  cert: Certificate
  /** The task screen countersigns through the task (which also approves it). */
  hideCountersign?: boolean
}) {
  const { t } = useTranslation('fitness')
  const apiError = useApiError()
  const act = useCertificateAction()
  const [asking, setAsking] = useState<'refuse' | 'revoke' | null>(null)
  const run = (action: 'countersign' | 'refuse' | 'revoke', reason?: string) =>
    act
      .mutateAsync({ id: cert.id, action, ...(reason === undefined ? {} : { reason }) })
      .then(() => toast.success(t(`cert.done.${action}`)))
      .catch((e: unknown) => toast.error(apiError(e)))
  return (
    <div className="flex flex-wrap gap-2">
      <Button
        variant="outline"
        className="min-h-11"
        onClick={() => void certificatePdf(cert.id).catch((e: unknown) => toast.error(apiError(e)))}
      >
        {t('cert.pdf')}
      </Button>
      <Can perm="fitness.countersign">
        {cert.status === 'PENDING_COUNTERSIGN' ? (
          <>
            {hideCountersign ? null : (
              <Button
                className="min-h-11"
                disabled={act.isPending}
                onClick={() => void run('countersign')}
              >
                {t('cert.countersign')}
              </Button>
            )}
            <Button variant="outline" className="min-h-11" onClick={() => setAsking('refuse')}>
              {t('cert.refuse')}
            </Button>
          </>
        ) : null}
        {cert.status === 'VALID' ? (
          <Button variant="outline" className="min-h-11" onClick={() => setAsking('revoke')}>
            {t('cert.revoke')}
          </Button>
        ) : null}
      </Can>
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          destructive
          title={t(`cert.${asking}Title`, { no: cert.cert_no })}
          confirmLabel={t(`cert.${asking}`)}
          onCancel={() => setAsking(null)}
          onConfirm={(reason) => {
            const which = asking
            setAsking(null)
            void run(which, reason)
          }}
        />
      ) : null}
    </div>
  )
}
