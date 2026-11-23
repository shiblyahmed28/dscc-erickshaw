import type { components } from '@/shared/api/schema'

type S = components['schemas']

export type OpZone = S['OpZone']
export type AdminZone = S['AdminZone']
export type Ward = S['Ward']
export type LayerKind = 'routes' | 'restricted-roads' | 'slow-areas'
export type BoundarySource = 'OFFICIAL' | 'OSM' | 'DSCC_MAP_TRACED' | 'SAMPLE'

/** A row of any layer list (routes, restricted roads, slow areas); extra fields depend on the kind. */
export interface LayerRow {
  id: string
  name_bn: string
  name_en: string
  boundary_source: BoundarySource
  is_active: boolean
  code?: string
  op_zone?: string
  status?: string
  approval_ref?: string
  reason?: string
  authority_ref?: string
  kind?: string
  speed_limit_kmh?: number
  valid_from?: string | null
  valid_to?: string | null
  geometry?: unknown
}
