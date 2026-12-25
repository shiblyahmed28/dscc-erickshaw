import { useTranslation } from 'react-i18next'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import type { ContrastRow } from '../types'

/** "Can it be read?": every pair with its ratio, the same numbers the server holds publishing to. */
export function ContrastList({ rows }: { rows: ContrastRow[] }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  return (
    <ul className="m-0 grid list-none gap-1 p-0" aria-label={t('appearance.contrast.title')}>
      {rows.map((row) => (
        <li
          key={row.id}
          data-pair={row.id}
          data-ok={row.ok}
          className="flex items-center justify-between gap-3 border-b border-line py-1 text-sm"
        >
          <span>{lang === 'bn' ? row.label_bn : row.label_en}</span>
          <span className={cn('font-semibold', row.ok ? 'text-good' : 'text-bad')}>
            {formatNumber(row.ratio, lang, { decimals: 2 })}
            {` : ${formatNumber(1, lang)} `}
            {row.ok ? '✓' : '✕'}
            <span className="ml-1 text-xs font-normal text-muted">
              {row.builtin
                ? t('appearance.contrast.builtin')
                : t('appearance.contrast.min', { min: row.minimum })}
            </span>
          </span>
        </li>
      ))}
    </ul>
  )
}
