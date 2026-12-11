import type { KeyboardEvent } from 'react'

/** Arrow keys on a radio of a `role="radiogroup"`: the next (or previous) radio takes focus and
 * is chosen, as a native radio group does. Tab and Enter keep working. Put it on each radio. */
export function radioKeys(e: KeyboardEvent<HTMLElement>): void {
  const forward = e.key === 'ArrowRight' || e.key === 'ArrowDown'
  const back = e.key === 'ArrowLeft' || e.key === 'ArrowUp'
  if (!forward && !back) return
  const radios = Array.from(
    (
      e.currentTarget.closest('[role="radiogroup"]') ?? e.currentTarget
    ).querySelectorAll<HTMLButtonElement>('[role="radio"]:not(:disabled)'),
  )
  const at = radios.indexOf(document.activeElement as HTMLButtonElement)
  if (at < 0 || radios.length < 2) return
  e.preventDefault()
  const next = radios[(at + (forward ? 1 : -1) + radios.length) % radios.length]
  next?.focus()
  next?.click()
}
