import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

interface Props {
  title: string
  /** One sentence that says what the chart shows (the biggest value, the trend, ...). */
  summary: string
  chart: ReactNode
  /** The data behind the chart, for the "show data" table. */
  table: { head: [string, string]; rows: [string, string][] }
  note?: string
  empty?: boolean
}

/** A chart with its text summary and a table toggle: nothing is conveyed by the picture alone. */
export function ChartCard({ title, summary, chart, table, note, empty }: Props) {
  const { t } = useTranslation('dashboard')
  const [show, setShow] = useState(false)
  return (
    <section
      aria-label={title}
      className="grid content-start gap-2 rounded-xl border border-line bg-surface p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="m-0 text-sm font-semibold">{title}</h3>
        {note ? <span className="text-xs text-muted">{note}</span> : null}
      </div>
      {empty ? (
        <p className="m-0 py-8 text-center text-sm text-muted">{t('charts.empty')}</p>
      ) : (
        chart
      )}
      <p className="m-0 text-xs text-muted">{summary}</p>
      {!empty ? (
        <>
          <button
            type="button"
            aria-expanded={show}
            onClick={() => setShow((s) => !s)}
            className="min-h-11 justify-self-start text-xs text-brand"
          >
            {show ? t('charts.hideData') : t('charts.showData')}
          </button>
          {show ? (
            <table className="w-full text-xs" aria-label={`${title}: ${t('charts.data')}`}>
              <thead>
                <tr>
                  <th scope="col" className="text-start">
                    {table.head[0]}
                  </th>
                  <th scope="col" className="text-end">
                    {table.head[1]}
                  </th>
                </tr>
              </thead>
              <tbody>
                {table.rows.map(([a, b]) => (
                  <tr key={a}>
                    <td className="border-t border-line py-1">{a}</td>
                    <td className="border-t border-line py-1 text-end">{b}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
        </>
      ) : null}
    </section>
  )
}
