// The super admin "acts as" a citizen or a manufacturer (ADR-W-025): the chosen id is kept for the
// browser tab and sent as a header on that portal's API only. Nobody else's requests change.

export type ActAsKind = 'citizen' | 'manufacturer'

const KEY: Record<ActAsKind, string> = {
  citizen: 'dscc.actAs.citizen',
  manufacturer: 'dscc.actAs.manufacturer',
}
const HEADER: Record<ActAsKind, string> = {
  citizen: 'X-Act-As-Citizen',
  manufacturer: 'X-Act-As-Manufacturer',
}
// the manufacturer's own portal is two APIs: the chassis and sales (`/fleet/portal/`) and the
// licence and model applications (`/manufacturing/portal/`, X5), and its chassis chips
// (`/tags/portal/`, X13.2); the models page reads the first two
const PREFIX: Record<ActAsKind, readonly string[]> = {
  citizen: ['/citizen/'],
  manufacturer: ['/fleet/portal/', '/manufacturing/portal/', '/tags/portal/'],
}
const EVENT = 'dscc:act-as-change'

export interface ActAsChoice {
  id: string
  label: string
  /** The chosen one's own name, without the contact in the label. */
  name?: string
}

export function getActAs(kind: ActAsKind): ActAsChoice | null {
  try {
    const raw = globalThis.sessionStorage?.getItem(KEY[kind])
    return raw ? (JSON.parse(raw) as ActAsChoice) : null
  } catch {
    return null
  }
}

export function setActAs(kind: ActAsKind, choice: ActAsChoice | null): void {
  try {
    if (choice) globalThis.sessionStorage?.setItem(KEY[kind], JSON.stringify(choice))
    else globalThis.sessionStorage?.removeItem(KEY[kind])
  } catch {
    /* storage may be blocked: the choice then lasts until reload only */
  }
  globalThis.dispatchEvent?.(new Event(EVENT))
}

export function onActAsChange(listener: () => void): () => void {
  globalThis.addEventListener?.(EVENT, listener)
  return () => globalThis.removeEventListener?.(EVENT, listener)
}

/** The header(s) a request to `path` carries (only the two portal APIs, only when chosen). */
export function actAsHeaders(path: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const kind of Object.keys(PREFIX) as ActAsKind[]) {
    const choice = PREFIX[kind].some((prefix) => path.includes(prefix)) ? getActAs(kind) : null
    if (choice) out[HEADER[kind]] = choice.id
  }
  return out
}
