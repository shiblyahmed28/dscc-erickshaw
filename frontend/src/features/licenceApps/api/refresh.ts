import type { QueryClient } from '@tanstack/react-query'

/** A licence application moves on when a visit is booked, a checklist is signed, the committee
 * decides or an officer approves, so each of these refreshes all of them (X11, I-57). */
const MOVED_TOGETHER = [
  ['licence-apps'],
  ['approvals'],
  ['committees'],
  ['checklists'],
  ['appointments'],
  ['appointment-slots'],
  ['licensing-options'],
  ['driving', 'exam'],
  ['driving', 'verification'],
  ['driving', 'permit'],
  ['garage', 'verification'],
  ['garage', 'site-visit'],
  ['finance'],
]

export async function refreshLicenceWork(qc: QueryClient) {
  await Promise.all(MOVED_TOGETHER.map((queryKey) => qc.invalidateQueries({ queryKey })))
}
