import {
  useCitizenTracker,
  useMyActions,
  useMyApplications,
  useMyVehicles,
} from '../api/citizenApi'
import { useCitizenDues } from '@/features/finance/api/financeApi'
import { useCitizenCases } from '@/features/enforcement/api/citizenCasesApi'

/** The Dhaka part of the day, for the greeting. */
export function dayPart(now = new Date()): 'morning' | 'noon' | 'evening' | 'night' {
  const hour = Number(
    new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Dhaka',
      hour: '2-digit',
      hour12: false,
    }).format(now),
  )
  return hour < 12 ? 'morning' : hour < 16 ? 'noon' : hour < 20 ? 'evening' : 'night'
}

/** The four service tiles of "নতুন আবেদন": the same kinds the chooser page (`/apply?kind=`) knows. */
export const SERVICE_TILES = [
  { kind: 'erickshaw', card: 'ERICKSHAW' },
  { kind: 'driving', card: 'DRIVING_LICENCE' },
  { kind: 'garage', card: 'GARAGE_LICENCE' },
  { kind: 'manufacturer', card: 'MANUFACTURER_LICENCE' },
] as const

/** What the Path and City File citizen homes show, from the same hooks the classic home and its
 * pages use: the task the citizen must do now, the journey of that application, and the counts
 * of vehicles, dues and cases. No new request, no decision made here. */
export function useCitizenHome() {
  const actions = useMyActions()
  const apps = useMyApplications()
  const vehicles = useMyVehicles()
  const dues = useCitizenDues()
  const cases = useCitizenCases()
  const todo = actions.data ?? []
  const first = todo[0]
  const app = first
    ? ((apps.data ?? []).find((a) => a.id === first.id) ?? (apps.data ?? [])[0])
    : (apps.data ?? [])[0]
  const tracker = useCitizenTracker(app?.id)
  return { todo, first, app, apps: apps.data ?? [], tracker, vehicles, dues, cases }
}
