import { useTranslation } from 'react-i18next'
import { StatusChip } from '@/shared/components/StatusChip'
import type { ChassisReview } from '../types'

/**
 * For reviewers and approvers: a red banner when the chassis was typed by hand and is not in the
 * DSCC chassis master, the decision once taken, and an "edited after selection" badge with before
 * and after when a master-filled field was changed (R3.2).
 */
export function ChassisReviewBanner({ review }: { review: ChassisReview | null | undefined }) {
  const { t } = useTranslation('applications')
  if (!review) return null
  return (
    <div className="grid gap-2" data-testid="chassis-review">
      {review.not_in_master ? (
        <div role="alert" className="rounded-xl border border-bad bg-bad/10 p-3 text-sm">
          <p className="m-0 font-semibold">{t('chassisReview.notInMaster')}</p>
          <p className="m-0 mt-1" dir="ltr">
            {review.chassis_no} · {review.motor_no}
            {review.manufacturer_name_text ? ` · ${review.manufacturer_name_text}` : ''}
            {review.model_name ? ` · ${review.model_name}` : ''}
          </p>
        </div>
      ) : null}
      {review.decision ? (
        <p role="status" className="m-0 text-sm">
          {t(`chassisReview.decision.${review.decision}`)}
          {review.decision_reason ? `: ${review.decision_reason}` : ''}
        </p>
      ) : null}
      {review.source === 'MASTER' && review.edits.length > 0 ? (
        <div role="status" className="rounded-xl border border-warn bg-warn/10 p-3 text-sm">
          <StatusChip variant="warning">{t('chassisReview.edited')}</StatusChip>
          <ul className="m-0 mt-1 list-disc ps-5">
            {review.edits.map((e) => (
              <li key={e.field}>
                {t(`chassisReview.field.${e.field}`, { defaultValue: e.field })}:{' '}
                <span dir="ltr">{String(e.master ?? '—')}</span> →{' '}
                <span dir="ltr">{String(e.value ?? '—')}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}
