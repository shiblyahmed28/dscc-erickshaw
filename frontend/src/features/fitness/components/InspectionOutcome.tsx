import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { citizenDefectNotice, useCitizenInspection } from '../api/fitnessApi'

/** The owner's view in the Citizen Portal: outcome, items to repair, and the defect notice. */
export function InspectionOutcome({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  const apiError = useApiError()
  const q = useCitizenInspection(applicationId)
  const insp = q.data?.inspection
  if (!insp) return null
  const n = (v: string | number | null) => formatNumber(Number(v ?? 0), lang)
  return (
    <section
      aria-label={t('citizen.title')}
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-sm font-semibold">{t('citizen.title')}</h3>
      {insp.result === 'PASS' ? (
        <p className="m-0 text-sm">
          {insp.certificate?.status === 'VALID' && insp.certificate.valid_until
            ? t('citizen.valid', { date: formatDate(insp.certificate.valid_until, lang) })
            : t('citizen.passed')}
        </p>
      ) : (
        <>
          <p className="m-0 text-sm">{t('citizen.failed')}</p>
          <ul className="m-0 grid gap-1 ps-5 text-sm">
            {insp.failed.map((f) => (
              <li key={f.name_en}>
                {lang === 'bn' ? f.name_bn : f.name_en}
                {f.measured_value !== null && f.limit_value !== null
                  ? ` — ${t('citizen.limit', { value: n(f.measured_value), unit: f.unit, limit: n(f.limit_value) })}`
                  : ''}
              </li>
            ))}
          </ul>
          {insp.has_defect_notice ? (
            <Button
              variant="outline"
              className="min-h-11 justify-self-start"
              onClick={() =>
                void citizenDefectNotice(applicationId).catch((e: unknown) =>
                  toast.error(apiError(e)),
                )
              }
            >
              {t('citizen.notice')}
            </Button>
          ) : null}
        </>
      )}
    </section>
  )
}
