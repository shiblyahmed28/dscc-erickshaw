import { useEffect, useState } from 'react'

/** Bumps when the theme or style (`data-skin`, `data-ui`, `class` on <html>) changes, so charts re-read the tokens. */
export function useThemeVersion(): number {
  const [version, setVersion] = useState(0)
  useEffect(() => {
    if (typeof MutationObserver === 'undefined') return
    const obs = new MutationObserver(() => setVersion((v) => v + 1))
    obs.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-skin', 'data-ui', 'class', 'data-theme'],
    })
    return () => obs.disconnect()
  }, [])
  return version
}
