/** Keys of the split inbox: J and K move through the list, A and R open the approve and return
 * forms. Never while typing in a field, never with a modifier, never while a dialog is open. */
export type InboxKey = 'next' | 'previous' | 'approve' | 'return'

export function inboxKey(e: {
  key: string
  ctrlKey: boolean
  metaKey: boolean
  altKey: boolean
  shiftKey?: boolean
  repeat?: boolean
  target: EventTarget | null
}): InboxKey | null {
  if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.repeat) return null
  const el = e.target as HTMLElement | null
  if (
    el?.closest?.(
      'input, textarea, select, [contenteditable=""], [contenteditable="true"], [role="textbox"], [role="combobox"]',
    )
  )
    return null
  if (
    typeof document !== 'undefined' &&
    document.querySelector('[role="dialog"], [role="alertdialog"], [role="menu"]')
  )
    return null
  switch (e.key.toLowerCase()) {
    case 'j':
      return 'next'
    case 'k':
      return 'previous'
    case 'a':
      return 'approve'
    case 'r':
      return 'return'
    default:
      return null
  }
}
