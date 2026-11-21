import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/shared/components/ui/sheet'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useDrilldown } from '../api/dashboardApi'
import type { DrilldownKpi } from '../types'
import { DrilldownTable } from './DrilldownTable'

interface Props {
  kpi: DrilldownKpi | null
  query: string
  /** Query string of the dashboard URL, to keep the filters on the full list page. */
  urlQuery: string
  onClose: () => void
}

/** First ten rows behind a KPI tile, with "View all" to the full list with the same filters. */
export function DrilldownDrawer({ kpi, query, urlQuery, onClose }: Props) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const apiError = useApiError()
  const q = useDrilldown(kpi, query, 1, 10)
  const rows = q.data?.results ?? []
  return (
    <Sheet open={kpi !== null} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-2xl">
        <SheetHeader>
          <SheetTitle>{kpi ? t(`kpi.${kpi}`) : ''}</SheetTitle>
          <SheetDescription>
            {q.data ? t('drawer.count', { count: formatNumber(q.data.count, lang) }) : ''}
          </SheetDescription>
        </SheetHeader>
        <div className="grid gap-3 px-4 pb-6">
          {q.isLoading ? (
            <LoadingState />
          ) : q.isError ? (
            <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
          ) : rows.length === 0 || !kpi ? (
            <EmptyState title={t('drawer.empty')} />
          ) : (
            <>
              <DrilldownTable kpi={kpi} rows={rows} />
              <Link
                to={`/dashboard/list/${kpi}${urlQuery ? `?${urlQuery}` : ''}`}
                className="min-h-11 py-2 font-semibold"
              >
                {t('drawer.viewAll')}
              </Link>
            </>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
