import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useAccess } from '@/shared/auth/useAccess'
import type { Pipeline } from '@/features/dashboard/types'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

/** "আবেদনের পথ": the steps of one service as the stations of a transit line, the waiting count over
 * each and the mean wait under it. The busiest station has a yellow dot and a flag. A station
 * opens the inbox at that step. Horizontal on a desk, vertical on a phone. */
export function TransitLine({
  pipeline,
  service,
  onService,
  compact,
}: {
  pipeline: Pipeline | undefined
  service: string
  onService: (code: string) => void
  /** The small version (the inbox's detail): no service choice, no counts. */
  compact?: boolean
}) {
  const { t } = useTranslation('dashboard')
  const { t: ta } = useTranslation('applications')
  const lang = useLang()
  const navigate = useNavigate()
  // an officer who cannot see every task opens the tasks open to take at that step
  const canAll = useAccess().has('approval.view_all')
  const steps = pipeline?.steps ?? []
  const chosen = pipeline?.service ?? service
  return (
    <section
      aria-label={t('poth.transit.title')}
      data-slot="transit-line"
      className="grid gap-3 rounded-[var(--radius)] border border-line bg-surface p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="m-0 text-[1.05rem] font-semibold">{t('poth.transit.title')}</h3>
        {pipeline?.services?.length ? (
          <label className="flex items-center gap-2 text-sm text-muted">
            {t('poth.transit.service')}
            <select
              value={chosen}
              onChange={(e) => onService(e.target.value)}
              className="min-h-11 rounded-[var(--radius)] border border-line-strong bg-surface px-2 text-ink"
            >
              {pipeline.services.map((s) => (
                <option key={s.code} value={s.code}>
                  {ta(`type.${s.code}`)} ({formatNumber(s.open, lang)})
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
      {steps.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('poth.transit.none')}</p>
      ) : (
        <div className="relative">
          <span
            aria-hidden
            className="absolute inset-x-6 top-[2.1rem] h-[3px] bg-ink max-[700px]:inset-x-auto max-[700px]:inset-y-4 max-[700px]:top-4 max-[700px]:left-[3.9rem] max-[700px]:h-auto max-[700px]:w-[3px]"
          />
          <ol
            className="relative m-0 flex list-none gap-0 p-0 max-[700px]:flex-col"
            data-slot="transit-stations"
          >
            {steps.map((s) => (
              <li key={s.step_no} className="relative flex-1 max-[700px]:flex-none">
                <button
                  type="button"
                  data-busiest={s.busiest || undefined}
                  data-step={s.step_no}
                  onClick={() =>
                    navigate(
                      `/approvals?view=${canAll ? 'all' : 'unclaimed'}&type=${encodeURIComponent(chosen)}&step=${s.step_no}`,
                    )
                  }
                  aria-label={`${pickLang(s as unknown as Record<string, unknown>, 'name', lang)}: ${t('poth.transit.waiting', { count: s.count, n: formatNumber(s.count, lang) })}`}
                  className="grid min-h-11 w-full justify-items-center gap-1 border-0 bg-transparent px-1 py-1 text-ink max-[700px]:grid-cols-[3rem_1.5rem_1fr] max-[700px]:justify-items-start max-[700px]:gap-3"
                >
                  <b className="text-[1.4rem] leading-none">{formatNumber(s.count, lang)}</b>
                  <span
                    aria-hidden
                    className={cn(
                      'z-10 size-4 rounded-full border-[3px] border-ink bg-surface',
                      s.busiest && 'border-[var(--signal-ink)] bg-[var(--signal)]',
                    )}
                  />
                  <span className="text-center text-[0.85rem] font-semibold max-[700px]:text-start">
                    {pickLang(s as unknown as Record<string, unknown>, 'name', lang)}
                    <small className="block font-normal text-muted">
                      {t('poth.transit.avg', {
                        n: formatNumber(s.avg_wait_days, lang),
                      })}
                    </small>
                    {s.busiest && !compact ? (
                      <small
                        data-slot="flag"
                        className="mt-0.5 inline-block rounded-[2px] bg-[var(--signal)] px-1.5 font-semibold text-[var(--signal-ink)]"
                      >
                        {t('poth.transit.busiest')}
                      </small>
                    ) : null}
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  )
}
