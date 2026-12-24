import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/** The API's page size (`StandardPagination`) when a request does not ask for another. */
export const API_PAGE_SIZE = 25

interface Props {
  total: number
  /** 1-based. */
  page: number
  pageSize?: number
  onPageChange: (page: number) => void
}

/** Total, previous, next: under every list the server answers a page at a time. */
export function Pager({ total, page, pageSize = API_PAGE_SIZE, onPageChange }: Props) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const pages = Math.max(1, Math.ceil(total / pageSize))
  return (
    <nav
      aria-label={t('table.rowsLabel')}
      className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-muted"
    >
      <span>{t('table.total', { count: formatNumber(total, lang) })}</span>
      <span className="flex items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          {t('table.previous')}
        </Button>
        <span aria-live="polite">
          {t('table.page', {
            page: formatNumber(page, lang),
            pages: formatNumber(pages, lang),
          })}
        </span>
        <Button
          variant="outline"
          size="sm"
          disabled={page >= pages}
          onClick={() => onPageChange(page + 1)}
        >
          {t('table.next')}
        </Button>
      </span>
    </nav>
  )
}
