import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { VersionStatus } from '../types'

export interface VersionLike {
  id: string
  gazette_ref: string
  effective_from: string
  effective_to: string | null
  status: VersionStatus
  editable: boolean
}

const VARIANT = { CURRENT: 'good', FUTURE: 'warning', PAST: 'neutral' } as const

interface Props<T extends VersionLike> {
  versions: T[]
  /** What the version holds, in words (a rule value, a fee amount). */
  render: (version: T) => ReactNode
  onEdit?: ((version: T) => void) | undefined
  onDelete?: ((version: T) => void) | undefined
  /** Translation namespace keys for the labels (rules.* or fees.*). */
  labels: { editFuture: string; deleteFuture: string }
}

/** History timeline, newest first; scheduled versions can be edited or deleted. */
export function VersionList<T extends VersionLike>({
  versions,
  render,
  onEdit,
  onDelete,
  labels,
}: Props<T>) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  return (
    <ol className="m-0 grid list-none gap-2 p-0">
      {[...versions].reverse().map((v) => (
        <li key={v.id} className="grid gap-1 rounded-lg border border-line bg-surface p-3">
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip variant={VARIANT[v.status]}>{t(`rules.status.${v.status}`)}</StatusChip>
            <span className="font-semibold">{render(v)}</span>
          </div>
          <p className="m-0 text-[12.5px] text-muted">
            {formatDate(v.effective_from, lang)} →{' '}
            {v.effective_to ? formatDate(v.effective_to, lang) : t('rules.open')}
            {v.gazette_ref ? ` · ${v.gazette_ref}` : ''}
          </p>
          {v.editable && (onEdit || onDelete) ? (
            <div className="flex gap-2">
              {onEdit ? (
                <Button size="sm" variant="outline" onClick={() => onEdit(v)}>
                  {t(labels.editFuture)}
                </Button>
              ) : null}
              {onDelete ? (
                <Button size="sm" variant="ghost" onClick={() => onDelete(v)}>
                  {t(labels.deleteFuture)}
                </Button>
              ) : null}
            </div>
          ) : null}
        </li>
      ))}
    </ol>
  )
}
