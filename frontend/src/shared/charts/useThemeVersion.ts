import { useEffect, useState } from 'react'

/** Bumps when the theme (`data-skin` / `class` on <html>) changes, so charts re-read the tokens. */
export function useThemeVersion(): number {
  const [version, setVersion] = useState(0)
  useEffect(() => {
    if (typeof MutationObserver === 'undefined') return
    const obs = new MutationObserver(() => setVersion((v) => v + 1))
    obs.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-skin', 'class', 'data-theme'],
    })
    return () => obs.disconnect()
  }, [])
  return version
}
