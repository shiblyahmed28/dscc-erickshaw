import { useMyLicences } from '@/features/licences/api/licenceApi'
import { useMyVehicles } from '../api/citizenApi'

export interface RenewalDue {
  id: string
  /** A chassis number, or a licence number. */
  no: string
  kind: 'FITNESS' | 'LICENCE'
  until: string | null
  expired: boolean
}

/** What the citizen should renew now: the fitness of an e-rickshaw or a licence, near its end or
 * past it, with no renewal started. The server says when (its reminder days). */
export function useRenewalsDue(): RenewalDue[] {
  const vehicles = useMyVehicles()
  const licences = useMyLicences()
  return [
    ...(vehicles.data ?? []).flatMap((v): RenewalDue[] => {
      const f = v.registration?.fitness
      if (!f || f.renewal_application_id || (f.state !== 'EXPIRING' && f.state !== 'EXPIRED'))
        return []
      return [
        {
          id: v.id,
          no: v.chassis_no,
          kind: 'FITNESS',
          until: f.valid_until,
          expired: f.state === 'EXPIRED',
        },
      ]
    }),
    ...(licences.data ?? []).flatMap((l): RenewalDue[] =>
      l.renewal?.can_start && !l.renewal.application_id
        ? [
            {
              id: l.id,
              no: l.licence_no,
              kind: 'LICENCE',
              until: l.valid_until,
              expired: l.status === 'EXPIRED',
            },
          ]
        : [],
    ),
  ]
}
