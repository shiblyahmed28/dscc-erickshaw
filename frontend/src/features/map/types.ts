export type LayerKey =
  | 'zones'
  | 'badges'
  | 'wards'
  | 'adminZones'
  | 'areas'
  | 'garages'
  | 'charging'
  | 'parking'
  | 'routes'
  | 'restricted'
  | 'slow'
  | 'heat'
  | 'scans'

export type Layers = Record<LayerKey, boolean>
export type HeatWindow = 'observed' | '24h' | 'active'
export type WardMetric = 'registered' | 'eligible' | 'observed'

/** What is on when the map first opens (UI_GUIDE §8: zones, badges, garages, routes, restricted roads). */
export const DEFAULT_LAYERS: Layers = {
  zones: true,
  badges: true,
  wards: false,
  adminZones: false,
  areas: true,
  garages: true,
  charging: false,
  parking: false,
  routes: true,
  restricted: true,
  slow: false,
  heat: false,
  scans: false,
}

export interface Viewport {
  /** minLon,minLat,maxLon,maxLat rounded to 0.01 degree so requests can be cached */
  bbox: string
  zoom: number
}

export interface LabelPoint {
  lat: number
  lon: number
}

export interface MapZone {
  op_zone_id: string
  code: string
  colour_hex: string
  name_bn: string
  name_en: string
  registered: number
  eligible: number
  observed: number
  active: number
  quota: number | null
  label_point: LabelPoint | null
}

export interface MapWard {
  ward_id: string
  number: number
  name_bn: string
  name_en: string
  registered: number
  eligible: number
  observed: number
}

export interface MapSummary {
  asof: string
  windows: { observed_hours: number; active_days: number }
  zones: MapZone[]
  wards: MapWard[]
}

export interface ScanPoint {
  lat: number
  lon: number
  result: string
  out_of_zone: boolean
  age_minutes: number
  plate_no_bn: string
  plate_no_en: string
}

export interface Located {
  registration_no: string
  vehicle_id: string
  plate_no_bn: string
  plate_no_en: string
  zone: { id: string; code: string }
  garage: {
    id: string
    garage_no: string
    name_bn: string
    name_en: string
    lat: number
    lon: number
  } | null
}

export interface GarageVehicles {
  garage: { id: string; garage_no: string; name_bn: string; name_en: string; capacity: number }
  vehicles: Array<{
    vehicle_id: string
    registration_no: string
    plate_no_bn: string
    plate_no_en: string
    registration_status: string
    vehicle_status: string
    capacity: number
    owner_name_bn: string
    owner_name_en: string
  }>
}

export interface GarageFeatureProps {
  garage_no: string
  name_bn: string
  name_en: string
  capacity?: number
  has_charging?: boolean
  /** X7.3: the garage licence — its number, its last day and its status. */
  licence_no?: string
  licence_valid_to?: string | null
  licence_status?: string
  /** Places left; `null` when the garage has no limit. */
  free_places?: number | null
  occupied_count?: number
}
