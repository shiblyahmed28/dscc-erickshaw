import { useTranslation } from 'react-i18next'
import { StatusChip } from '@/shared/components/StatusChip'
import { cn } from '@/shared/utils/cn'

const REDACTED = '<redacted>'

type Snapshot = Record<string, unknown> | null

function sameValue(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b)
}

function keysOf(before: Snapshot, after: Snapshot): string[] {
  return [...new Set([...Object.keys(after ?? {}), ...Object.keys(before ?? {})])]
}

function Value({ value, present }: { value: unknown; present: boolean }) {
  const { t } = useTranslation('audit')
  if (!present) return <span className="text-muted">—</span>
  if (value === REDACTED) {
    return <em className="text-muted">{t('detail.hidden')}</em>
  }
  if (value !== null && typeof value === 'object') {
    return <code className="text-[12.5px] break-all">{JSON.stringify(value)}</code>
  }
  return <span className="break-all">{value === null ? 'null' : String(value)}</span>
}

/** Two-column before/after view of an audit record; redacted values show as "Hidden" / "গোপন". */
export function AuditDiff({ before, after }: { before: Snapshot; after: Snapshot }) {
  const { t } = useTranslation('audit')
  const keys = keysOf(before, after)
  if (keys.length === 0) return <p className="m-0 text-muted">{t('detail.noChanges')}</p>

  return (
    <div className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full border-collapse text-[13px]">
        <thead>
          <tr className="text-left text-muted">
            <th scope="col" className="border-b border-line px-2 py-2 font-medium">
              {t('detail.field')}
            </th>
            <th scope="col" className="border-b border-line px-2 py-2 font-medium">
              {t('detail.before')}
            </th>
            <th scope="col" className="border-b border-line px-2 py-2 font-medium">
              {t('detail.after')}
            </th>
          </tr>
        </thead>
        <tbody>
          {keys.map((key) => {
            const inBefore = before !== null && key in before
            const inAfter = after !== null && key in after
            const changed = inBefore !== inAfter || !sameValue(before?.[key], after?.[key]) // added, removed or edited
            return (
              <tr
                key={key}
                data-changed={changed}
                className={cn('border-b border-line last:border-b-0', changed && 'bg-warn/10')}
              >
                <th
                  scope="row"
                  className="px-2 py-1.5 text-left font-mono text-[12.5px] font-medium"
                >
                  {key}
                  {changed && before !== null ? (
                    <StatusChip variant="warning" className="ml-2">
                      {t('detail.changed')}
                    </StatusChip>
                  ) : null}
                </th>
                <td className="px-2 py-1.5">
                  <Value value={before?.[key]} present={inBefore} />
                </td>
                <td className="px-2 py-1.5">
                  <Value value={after?.[key]} present={inAfter} />
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
