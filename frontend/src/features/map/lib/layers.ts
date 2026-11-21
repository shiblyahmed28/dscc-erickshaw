import { DEFAULT_LAYERS, type Layers } from '../types'

const KEY = 'dscc.map.layers'

/** Layer choices survive a reload (stored in the browser, never sent anywhere). */
export function loadLayers(storage: Pick<Storage, 'getItem'> = localStorage): Layers {
  try {
    const raw = storage.getItem(KEY)
    if (!raw) return { ...DEFAULT_LAYERS }
    const saved = JSON.parse(raw) as Partial<Layers>
    const out = { ...DEFAULT_LAYERS }
    for (const k of Object.keys(DEFAULT_LAYERS) as (keyof Layers)[]) {
      if (typeof saved[k] === 'boolean') out[k] = saved[k]
    }
    return out
  } catch {
    return { ...DEFAULT_LAYERS }
  }
}

export function saveLayers(layers: Layers, storage: Pick<Storage, 'setItem'> = localStorage): void {
  try {
    storage.setItem(KEY, JSON.stringify(layers))
  } catch {
    /* private mode: the choice just does not persist */
  }
}

/** Bounds as the API wants them, rounded to 0.01 degree (about 1 km) so nearby views share a cache entry. */
export function bboxOf(b: {
  getWest(): number
  getSouth(): number
  getEast(): number
  getNorth(): number
}): string {
  const r = (n: number, up: boolean) => (up ? Math.ceil(n * 100) / 100 : Math.floor(n * 100) / 100)
  return [
    r(b.getWest(), false),
    r(b.getSouth(), false),
    r(b.getEast(), true),
    r(b.getNorth(), true),
  ]
    .map((n) => n.toFixed(2))
    .join(',')
}
