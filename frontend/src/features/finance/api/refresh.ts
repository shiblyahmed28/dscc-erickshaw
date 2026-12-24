import type { QueryClient } from '@tanstack/react-query'

/** Everything a payment (or its reversal) moves: the application's status and tasks, the licence
 * application, the fitness and the vehicle profile, a case (X11, I-51). */
const MOVED_BY_A_PAYMENT = [
  ['finance'],
  ['citizen'],
  ['applications'],
  ['approvals'],
  ['licence-apps'],
  ['fitness'],
  ['fleet', 'profile'],
  ['enforcement'],
]

export function refreshAfterPayment(qc: QueryClient) {
  for (const queryKey of MOVED_BY_A_PAYMENT) void qc.invalidateQueries({ queryKey })
}
