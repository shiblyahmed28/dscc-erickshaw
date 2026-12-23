import { useState } from 'react'
import type { TaskCounts } from './types'

/** The list the inbox opens on: the officer's own, unless it is empty and there is work to take.
 * Decided once, when the counts first arrive, so the list never jumps under the reader. */
export function useFirstView(counts: TaskCounts | undefined): 'mine' | 'unclaimed' {
  const [first, setFirst] = useState<'mine' | 'unclaimed' | null>(null)
  if (first === null && counts) {
    setFirst(counts.mine === 0 && counts.unclaimed > 0 ? 'unclaimed' : 'mine')
  }
  return first ?? 'mine'
}
