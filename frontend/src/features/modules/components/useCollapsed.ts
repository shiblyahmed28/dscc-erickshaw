import { useState } from 'react'

const KEY = 'dscc.menu.collapsed'

function read(): string[] {
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(raw) ? raw.filter((x): x is string => typeof x === 'string') : []
  } catch {
    return [] // no storage (private window): everything open
  }
}

/** Which menu modules the user has closed, kept on this device. */
export function useCollapsed() {
  const [closed, setClosed] = useState<string[]>(read)
  const toggle = (module: string) =>
    setClosed((current) => {
      const next = current.includes(module)
        ? current.filter((m) => m !== module)
        : [...current, module]
      try {
        localStorage.setItem(KEY, JSON.stringify(next))
      } catch {
        // not kept
      }
      return next
    })
  return { isClosed: (module: string) => closed.includes(module), toggle }
}
