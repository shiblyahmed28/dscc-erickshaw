import { Layers as LayersIcon } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Field, selectClass } from '@/features/iam/components/fields'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { HeatWindow, LayerKey, Layers, WardMetric } from '../types'

interface Props {
  layers: Layers
  onToggle: (key: LayerKey) => void
  heatWindow: HeatWindow
  onWindow: (w: HeatWindow) => void
  wardMetric: WardMetric
  onMetric: (m: WardMetric) => void
  /** Hours / days of the observed and active windows, from the rules. */
  windows?: { observed_hours: number; active_days: number }
}

const GROUPS: { title: string; keys: LayerKey[] }[] = [
  { title: 'group.areas', keys: ['zones', 'badges', 'wards', 'adminZones', 'areas'] },
  { title: 'group.places', keys: ['garages', 'charging', 'parking'] },
  { title: 'group.roads', keys: ['routes', 'restricted', 'slow'] },
  { title: 'group.fieldData', keys: ['heat', 'scans'] },
]

/** Layer switches (kept in the browser), the observed window, the ward metric and the GPS layer
 * that is switched off until GPS exists (P9). On a phone it collapses behind one button. */
export function LayerControl({
  layers,
  onToggle,
  heatWindow,
  onWindow,
  wardMetric,
  onMetric,
  windows,
}: Props) {
  const { t } = useTranslation('map')
  const lang = useLang()
  const [open, setOpen] = useState(() => typeof window === 'undefined' || window.innerWidth >= 768)
  return (
    <div className="grid max-w-[260px] gap-2 rounded-xl border border-line bg-surface p-2 text-sm shadow-lg">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex min-h-11 items-center gap-2 font-semibold"
      >
        <LayersIcon aria-hidden className="size-4" />
        {t('layers.title')}
      </button>
      {open ? (
        <div className="grid max-h-[60vh] gap-2 overflow-auto">
          {GROUPS.map((g) => (
            <fieldset key={g.title} className="m-0 grid gap-0.5 border-0 p-0">
              <legend className="text-xs font-semibold text-muted">{t(g.title)}</legend>
              {g.keys.map((k) => (
                <label key={k} className="flex min-h-11 items-center gap-2">
                  <input type="checkbox" checked={layers[k]} onChange={() => onToggle(k)} />
                  {t(`layer.${k}`)}
                </label>
              ))}
            </fieldset>
          ))}
          <label className="flex min-h-11 items-center gap-2 text-muted" title={t('layer.gpsHint')}>
            <input type="checkbox" disabled checked={false} aria-describedby="gps-hint" />
            {t('layer.gps')}
          </label>
          <span id="gps-hint" className="sr-only">
            {t('layer.gpsHint')}
          </span>
          {layers.heat || layers.scans ? (
            <Field label={t('window.label')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={heatWindow}
                  onChange={(e) => onWindow(e.target.value as HeatWindow)}
                >
                  <option value="observed">
                    {t('window.observed', {
                      hours: formatNumber(windows?.observed_hours ?? 0, lang),
                    })}
                  </option>
                  <option value="24h">{t('window.day')}</option>
                  <option value="active">
                    {t('window.active', { days: formatNumber(windows?.active_days ?? 0, lang) })}
                  </option>
                </select>
              )}
            </Field>
          ) : null}
          {layers.wards ? (
            <Field label={t('metric.label')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={wardMetric}
                  onChange={(e) => onMetric(e.target.value as WardMetric)}
                >
                  {(['registered', 'eligible', 'observed'] as const).map((m) => (
                    <option key={m} value={m}>
                      {t(`metric.${m}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}
