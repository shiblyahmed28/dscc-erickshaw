import { useEffect } from 'react'
import { useMap, useMapEvents } from 'react-leaflet'
import { bboxOf } from '../lib/layers'
import type { Viewport } from '../types'

/** Reports the visible area (rounded) and zoom whenever the map settles. Place it inside the map. */
export function ViewportTracker({ onChange }: { onChange: (v: Viewport) => void }) {
  const map = useMap()
  const emit = () => onChange({ bbox: bboxOf(map.getBounds()), zoom: map.getZoom() })
  useEffect(() => {
    emit()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useMapEvents({ moveend: emit, zoomend: emit })
  return null
}
