import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useTaskAction } from '@/features/approvals/api/approvalApi'
import type { ApprovalTaskDetail } from '@/features/approvals/types'
import { defectNoticePdf, useStartInspection } from '../api/fitnessApi'
import { CertificateActions } from './CertificateActions'
import { CertificateChip, ResultChip } from './CertificateChip'

/**
 * Fitness part of the task screen: the Inspector starts or continues the inspection; the Traffic
 * Division countersigns (which also approves the task) or refuses. Gate messages in the decision
 * panel stay the authority; this panel only makes the next action one click.
 */
export function FitnessPanel({ task }: { task: ApprovalTaskDetail }) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const start = useStartInspection()
  const act = useTaskAction(task.id)
  const f = task.fitness
  const gates = task.step.gates
  if (!f || !(gates.includes('INSPECTION_PASSED') || gates.includes('FITNESS_COUNTERSIGNED')))
    return null
  const insp = f.inspection
  const cert = f.certificate
  const open = task.status === 'PENDING' && task.can_act
  const redo = !!insp && !insp.open && (insp.result === 'FAIL' || insp.needs_reinspection)
  const blocked = redo ? insp.reinspection_block : null
  const begin = () =>
    start
      .mutateAsync({
        vehicle: f.vehicle_id,
        kind: redo ? 'REINSPECTION' : 'INITIAL',
        application_id: task.application.id,
      })
      .then((n) => navigate(`/fitness/inspections/${n.id}`))
      .catch((e: unknown) => toast.error(apiError(e)))
  const countersign = () =>
    act
      .mutateAsync({ action: 'countersign', body: {} })
      .then(() => toast.success(t('cert.done.countersignApproved')))
      .catch((e: unknown) => toast.error(apiError(e)))

  return (
    <section aria-label={t('panel.title')} className="grid gap-3">
      {insp ? (
        <div className="flex flex-wrap items-center gap-2">
          <Link to={`/fitness/inspections/${insp.id}`} className="font-semibold">
            {insp.inspection_no}
          </Link>
          <span className="text-sm text-muted">{t(`kind.${insp.kind}`)}</span>
          <ResultChip result={insp.result} />
          {insp.has_defect_notice ? (
            <Button
              variant="outline"
              size="sm"
              className="min-h-11"
              onClick={() =>
                void defectNoticePdf(insp.id).catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('defect.pdf')}
            </Button>
          ) : null}
        </div>
      ) : (
        <p className="m-0 text-sm text-muted">{t('panel.none')}</p>
      )}
      {insp?.open ? (
        <Button asChild className="min-h-11 justify-self-start">
          <Link to={`/fitness/inspections/${insp.id}`}>{t('panel.continue')}</Link>
        </Button>
      ) : f.can_record && open && gates.includes('INSPECTION_PASSED') && (!insp || redo) ? (
        blocked ? (
          <p role="status" className="m-0 text-sm text-warn">
            {lang === 'bn' ? blocked.message_bn : blocked.message_en}
          </p>
        ) : (
          <Button
            className="min-h-11 justify-self-start"
            disabled={start.isPending}
            onClick={() => void begin()}
          >
            {redo ? t('panel.reinspect') : t('panel.start')}
          </Button>
        )
      ) : null}
      {cert ? (
        <div className="grid gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span>{cert.cert_no}</span>
            <CertificateChip status={cert.status} />
            {cert.valid_until ? (
              <span className="text-xs text-muted">
                {t('cert.until', { date: formatDate(cert.valid_until, lang) })}
              </span>
            ) : null}
          </div>
          {cert.status === 'PENDING_COUNTERSIGN' &&
          f.can_countersign &&
          open &&
          gates.includes('FITNESS_COUNTERSIGNED') ? (
            <div className="flex flex-wrap gap-2">
              <Button
                className="min-h-11"
                disabled={act.isPending}
                onClick={() => void countersign()}
              >
                {t('panel.countersign')}
              </Button>
              <CertificateActions cert={cert} hideCountersign />
            </div>
          ) : (
            <CertificateActions cert={cert} />
          )}
        </div>
      ) : null}
    </section>
  )
}
