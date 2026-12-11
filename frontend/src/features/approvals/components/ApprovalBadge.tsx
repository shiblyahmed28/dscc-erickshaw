import { useTranslation } from 'react-i18next'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useTaskCounts } from '../api/approvalApi'

/** Sidebar count next to "My approvals": my open tasks (and how many are overdue, in words). */
export function ApprovalBadge() {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const counts = useTaskCounts()
  const total = (counts.data?.mine ?? 0) + (counts.data?.unclaimed ?? 0)
  if (!counts.data || total === 0) return null
  return (
    <span
      data-slot="count"
      className="ms-auto inline-grid min-w-6 place-items-center rounded-full bg-accent px-1.5 text-xs font-semibold text-white"
      aria-label={t('badge.label', {
        mine: formatNumber(counts.data.mine, lang),
        unclaimed: formatNumber(counts.data.unclaimed, lang),
        overdue: formatNumber(counts.data.overdue, lang),
      })}
    >
      {formatNumber(total, lang)}
    </span>
  )
}
