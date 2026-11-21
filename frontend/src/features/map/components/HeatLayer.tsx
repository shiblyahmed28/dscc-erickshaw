import 'leaflet.heat'
import L from 'leaflet'
import { useEffect } from 'react'
import { useMap } from 'react-leaflet'

interface HeatLayerInstance {
  addTo: (map: L.Map) => HeatLayerInstance
  remove: () => void
}
type HeatFactory = (
  points: [number, number, number][],
  options: Record<string, number>,
) => HeatLayerInstance

/** Where e-rickshaws were observed: `cells` are `[lat, lon, weight 0..1]` from the server grid. */
export function HeatLayer({ cells }: { cells: number[][] | undefined }) {
  const map = useMap()
  useEffect(() => {
    if (!cells || cells.length === 0) return
    const heatLayer = (L as unknown as { heatLayer: HeatFactory }).heatLayer
    const layer = heatLayer(cells as [number, number, number][], {
      radius: 28,
      blur: 22,
      maxZoom: 16,
      minOpacity: 0.35,
    })
    layer.addTo(map)
    return () => {
      layer.remove()
    }
  }, [map, cells])
  return null
}
