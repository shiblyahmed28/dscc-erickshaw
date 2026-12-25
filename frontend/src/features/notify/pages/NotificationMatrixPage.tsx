import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import { useMatrix, useSetCell } from '../api/notifyApi'
import type { Channel, MatrixColumn } from '../types'

const SHORT: Record<Channel, string> = { EMAIL: '✉', SMS: 'SMS', IN_APP: '🔔', PUSH: '📱' }

/**
 * The notification matrix (W2.2): one row per event, one column per recipient kind (applicant,
 * owner, drivers, a role, an organisation), and in every cell the channels that recipient gets.
 * A change is saved at once and audited; a channel switched on for the first time gets a text copied
 * from the event's in-app text (edit it on the notification settings page).
 */
export default function NotificationMatrixPage() {
  const { t } = useTranslation('notify')
  const lang = useLang()
  const apiError = useApiError()
  const matrix = useMatrix()
  const setCell = useSetCell()
  const [extra, setExtra] = useState<MatrixColumn[]>([])
  const [pick, setPick] = useState('')

  const columns = useMemo(() => {
    const known = matrix.data?.columns ?? []
    const have = new Set(known.map((c) => c.audience))
    return [...known, ...extra.filter((c) => !have.has(c.audience))]
  }, [matrix.data, extra])

  // a heading row before the first event of every module
  const rows = useMemo(
    () =>
      (matrix.data?.events ?? []).map((e, i, all) => ({
        e,
        head: i === 0 || all[i - 1]?.module !== e.module,
      })),
    [matrix.data],
  )

  if (matrix.isPending) return <LoadingState />
  if (matrix.isError || !matrix.data) return <EmptyState title={t('matrix.error')} />
  const data = matrix.data

  const toggle = (event: string, audience: string, channel: Channel) => {
    const current = data.cells[`${event}|${audience}`]?.channels ?? []
    const next = current.includes(channel)
      ? current.filter((c) => c !== channel)
      : [...current, channel]
    setCell.mutate(
      { event_code: event, audience, channels: next },
      { onError: (e) => toast.error(apiError(e)) },
    )
  }

  const addColumn = () => {
    if (!pick) return
    const [kind, code] = pick.split(':') as [string, string]
    const list = kind === 'ROLE' ? data.add_options.roles : data.add_options.organisations
    const found = list.find((x) => x.code === code)
    if (!found) return
    setExtra((cols) => [
      ...cols,
      { audience: pick, label: { bn: found.name_bn, en: found.name_en } },
    ])
    setPick('')
  }

  return (
    <div className="grid gap-4">
      <PageHeader title={t('matrix.title')} subtitle={t('matrix.subtitle')} />
      <p className="m-0 text-sm text-muted">
        {t('matrix.legend')}{' '}
        {data.channels.map((c) => `${SHORT[c]} ${t(`channel.${c}`)}`).join(' · ')} ·{' '}
        <Link to="/settings/notifications">{t('matrix.editTexts')}</Link>
      </p>
      <div className="flex flex-wrap items-end gap-2">
        <label className="grid gap-1 text-sm">
          {t('matrix.addColumn')}
          <select
            value={pick}
            onChange={(e) => setPick(e.target.value)}
            className="min-h-11 rounded-md border border-line bg-surface px-2"
          >
            <option value="">—</option>
            <optgroup label={t('matrix.roles')}>
              {data.add_options.roles.map((r) => (
                <option key={r.code} value={`ROLE:${r.code}`}>
                  {lang === 'bn' ? r.name_bn : r.name_en}
                </option>
              ))}
            </optgroup>
            <optgroup label={t('matrix.organisations')}>
              {data.add_options.organisations.map((o) => (
                <option key={o.code} value={`ORGANISATION:${o.code}`}>
                  {lang === 'bn' ? o.name_bn : o.name_en}
                </option>
              ))}
            </optgroup>
          </select>
        </label>
        <Button type="button" className="min-h-11" disabled={!pick} onClick={addColumn}>
          {t('matrix.add')}
        </Button>
      </div>
      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <thead>
            <tr className="bg-soft">
              <th className="sticky left-0 z-10 min-w-56 bg-soft p-2 text-left">
                {t('matrix.event')}
              </th>
              {columns.map((c) => (
                <th key={c.audience} scope="col" className="min-w-36 p-2 text-left">
                  {lang === 'bn' ? c.label.bn : c.label.en}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map(({ e, head }) => {
              return [
                head ? (
                  <tr key={`m-${e.module}`} className="bg-soft/60">
                    <th
                      colSpan={columns.length + 1}
                      scope="colgroup"
                      className="sticky left-0 p-2 text-left font-semibold"
                    >
                      {t(`matrix.module.${e.module}`, { defaultValue: e.module })}
                    </th>
                  </tr>
                ) : null,
                <tr key={e.code} className="border-t border-line">
                  <th scope="row" className="sticky left-0 bg-surface p-2 text-left font-normal">
                    <div>{lang === 'bn' ? e.name_bn : e.name_en}</div>
                    <div className="text-xs text-muted">{e.code}</div>
                  </th>
                  {columns.map((c) => {
                    const on = data.cells[`${e.code}|${c.audience}`]?.channels ?? []
                    return (
                      <td key={c.audience} className="p-1.5 align-top">
                        {e.has_context ? (
                          <div className="flex flex-wrap gap-1">
                            {data.channels.map((ch) => (
                              <button
                                key={ch}
                                type="button"
                                aria-pressed={on.includes(ch)}
                                aria-label={`${lang === 'bn' ? e.name_bn : e.name_en} · ${
                                  lang === 'bn' ? c.label.bn : c.label.en
                                } · ${t(`channel.${ch}`)}`}
                                onClick={() => toggle(e.code, c.audience, ch)}
                                disabled={setCell.isPending}
                                className={`min-h-9 min-w-9 rounded border px-1.5 text-xs ${
                                  on.includes(ch)
                                    ? 'border-brand bg-brand text-white'
                                    : 'border-line bg-surface text-muted'
                                }`}
                              >
                                {SHORT[ch]}
                              </button>
                            ))}
                          </div>
                        ) : (
                          <span className="text-xs text-muted">{t('matrix.internal')}</span>
                        )}
                      </td>
                    )
                  })}
                </tr>,
              ]
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
