import { flexRender, useTable, type ColumnDef, type RowData } from '@tanstack/react-table'
import { useTranslation } from 'react-i18next'
import { EmptyState } from '@/shared/components/EmptyState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { dataTableFeatures, type DataTableFeatures } from './dataTableColumns'

interface Props<T extends RowData> {
  columns: ColumnDef<DataTableFeatures, T>[]
  data: T[]
  getRowId: (row: T) => string
  /** Accessible name of the table. */
  caption: string
  isLoading?: boolean
  onRowClick?: (row: T) => void
  /** 1-based page of a server-paged list. */
  page?: number
  pageSize?: number
  total?: number
  onPageChange?: (page: number) => void
  emptyTitle?: string
  className?: string
  /** Ids of columns the user has hidden (the Path register's column chooser). */
  hiddenColumns?: string[]
}

export function DataTable<T extends RowData>({
  columns,
  data,
  getRowId,
  caption,
  isLoading,
  onRowClick,
  page = 1,
  pageSize = 25,
  total,
  onPageChange,
  emptyTitle,
  className,
  hiddenColumns,
}: Props<T>) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const table = useTable<DataTableFeatures, T>({
    features: dataTableFeatures,
    columns: hiddenColumns?.length
      ? columns.filter((c) => !hiddenColumns.includes(String(c.id)))
      : columns,
    data,
    getRowId,
  })
  const pages = total === undefined ? 1 : Math.max(1, Math.ceil(total / pageSize))

  if (isLoading) return <LoadingState />
  if (data.length === 0) return <EmptyState title={emptyTitle} />

  return (
    <div data-slot="data-table" className={cn('grid gap-3', className)}>
      {/* X18 B-013 (WCAG 2.1.1): a table wider than its box scrolls sideways, and a keyboard user
          can only scroll it when the box takes focus. The lint rule cannot know the box scrolls. */}
      <div
        // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
        tabIndex={0}
        className="overflow-x-auto rounded-xl border border-line bg-surface focus-visible:outline-2 focus-visible:outline-brand"
      >
        <table className="w-full border-collapse text-[13.5px]">
          <caption className="sr-only">{caption}</caption>
          <thead>
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id}>
                {group.headers.map((header) => (
                  <th
                    key={header.id}
                    scope="col"
                    className="border-b border-line px-2 py-2.5 text-left text-[12.5px] font-medium text-muted"
                  >
                    {header.isPlaceholder
                      ? null
                      : flexRender(header.column.columnDef.header, header.getContext())}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((row) => (
              <tr
                key={row.id}
                className={cn(
                  'border-b border-line last:border-b-0',
                  onRowClick && 'cursor-pointer hover:bg-soft/60',
                )}
                onClick={onRowClick ? () => onRowClick(row.original) : undefined}
              >
                {row.getAllCells().map((cell) => (
                  <td key={cell.id} className="px-2 py-2 align-middle">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {onPageChange && total !== undefined ? (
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
      ) : null}
    </div>
  )
}
