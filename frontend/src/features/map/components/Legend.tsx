import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

interface Zone {
  code: string
  colour_hex: string
  name_bn: string
  name_en: string
}

/** Collapsible legend: zone colours, line styles, the heat scale and what "observed" means. */
export function Legend({ zones }: { zones: Zone[] }) {
  const { t } = useTranslation('map')
  const lang = useLang()
  const [open, setOpen] = useState(false)
  return (
    <div className="max-w-[300px] rounded-xl border border-line bg-surface p-2 text-xs shadow-lg">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="min-h-11 font-semibold"
      >
        {t('legend.title')}
      </button>
      {open ? (
        <div className="grid gap-1.5 pb-1">
          <ul className="m-0 grid list-none gap-1 p-0" aria-label={t('legend.zones')}>
            {zones.map((z) => (
              <li key={z.code} className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="size-3 rounded-sm border border-line"
                  style={{ backgroundColor: z.colour_hex }}
                />
                {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
              </li>
            ))}
          </ul>
          <ul className="m-0 grid list-none gap-1 p-0" aria-label={t('legend.lines')}>
            <li className="flex items-center gap-2">
              <span aria-hidden className="inline-block w-8 border-t-4 border-brand" />
              {t('legend.routes')}
            </li>
            <li className="flex items-center gap-2">
              <span aria-hidden className="inline-block w-8 border-t-2 border-dashed border-ink" />
              {t('legend.adminZones')}
            </li>
            <li className="flex items-center gap-2">
              <span aria-hidden className="inline-block w-8 border-t-4 border-dashed border-bad" />
              {t('legend.restricted')}
            </li>
            <li className="flex items-center gap-2">
              <span
                aria-hidden
                className="inline-block h-3 w-8 border-2 border-dotted border-warn bg-warn/30"
              />
              {t('legend.slow')}
            </li>
          </ul>
          <div className="flex items-center gap-2">
            <span
              aria-hidden
              className="inline-block h-3 w-16 rounded bg-gradient-to-r from-blue-300 via-yellow-300 to-red-500"
            />
            {t('legend.heat')}
          </div>
          <p className="m-0 text-muted">{t('legend.observed')}</p>
          <p className="m-0 text-muted">{t('legend.tiles')}</p>
        </div>
      ) : null}
    </div>
  )
}
