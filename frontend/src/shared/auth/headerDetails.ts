import type { Me } from './useMe'

/** The lines under the name (W1.3): roles, rank or designation, zone or office, organisation. */
export function headerDetails(me: Me | undefined, lang: 'bn' | 'en'): string[] {
  if (!me) return []
  const pick = (bn?: string, en?: string) => (lang === 'bn' ? bn || en : en || bn) ?? ''
  const roles = (me.roles ?? []).map((r) => pick(r.name_bn, r.name_en)).filter(Boolean)
  const rank = pick(me.rank_bn, me.rank_en) || pick(me.designation_bn, me.designation_en)
  const unit = me.unit ? pick(me.unit.name_bn, me.unit.name_en) : ''
  const org = me.organisation ? pick(me.organisation.name_bn, me.organisation.name_en) : ''
  return [roles.join(', '), rank, unit, org].filter(Boolean)
}
