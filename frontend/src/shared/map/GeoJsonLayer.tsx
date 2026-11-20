import { GeoJSON } from 'react-leaflet'
import type { GeoCollection, GeoFeature } from './geo'
import { styleFor, type LayerKind } from './layerStyle'

interface Props {
  kind: LayerKind
  data: GeoCollection
  /** Feature ids drawn highlighted (selected wards). */
  highlighted?: ReadonlySet<string>
  /** Label shown on each shape (zone code, ward number). */
  labelOf?: (feature: GeoFeature) => string | undefined
}

/** One GeoJSON layer styled for its kind. The `key` makes Leaflet redraw when the data changes. */
export function GeoJsonLayer({ kind, data, highlighted, labelOf }: Props) {
  const key = `${kind}:${data.features.length}:${data.features.map((f) => `${f.id}${String(f.properties?.colour_hex ?? '')}`).join('|')}:${[...(highlighted ?? [])].join(',')}`
  return (
    <GeoJSON
      key={key}
      data={data as never}
      style={(f) =>
        styleFor(
          kind,
          f as GeoFeature | undefined,
          highlighted?.has(String((f as GeoFeature | undefined)?.id)) ?? false,
        )
      }
      onEachFeature={(feature, layer) => {
        const label = labelOf?.(feature as GeoFeature)
        if (label) layer.bindTooltip(label, { permanent: kind === 'zones', direction: 'center' })
      }}
    />
  )
}
