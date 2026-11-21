import type { DrilldownKpi } from '../types'

export type Family = 'vehicle' | 'application' | 'scan' | 'invoice' | 'owner'

export function familyOf(kpi: DrilldownKpi): Family {
  if (kpi === 'in_review' || kpi === 'sla_breached') return 'application'
  if (kpi === 'out_of_zone') return 'scan'
  if (kpi === 'revenue') return 'invoice'
  if (kpi === 'owners_over_limit') return 'owner'
  return 'vehicle'
}
