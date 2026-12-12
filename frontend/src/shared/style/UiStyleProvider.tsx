import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { UiStyleContext } from './context'
import { loadFonts } from './fonts/loaders'
import { APPEARANCE_QUERY_KEY } from './preferences'
import {
  APPEARANCE_KEY,
  CHOICE_KEY,
  FALLBACK_APPEARANCE,
  isUiStyle,
  parseAppearance,
  readItem,
  resolveStyle,
  STYLE_KEY,
  STYLE_REGISTRY,
  URL_STYLE_KEY,
  writeItem,
  type Appearance,
  type UiStyle,
} from './styles'

/** How long a first visit waits for the appearance answer before drawing the page anyway. */
const FIRST_VISIT_WAIT_MS = 1500

function urlStyle(): UiStyle | null {
  const asked = new URLSearchParams(window.location.search).get('ui')
  if (isUiStyle(asked)) writeItem(URL_STYLE_KEY, asked, true)
  const kept = isUiStyle(asked) ? asked : readItem(URL_STYLE_KEY, true)
  return isUiStyle(kept) ? kept : null
}

function cachedAppearance(): Appearance | null {
  try {
    return parseAppearance(JSON.parse(readItem(APPEARANCE_KEY) ?? 'null'))
  } catch {
    return null
  }
}

/** Puts the style on `<html data-ui>` and loads its fonts (X12.1). */
export function UiStyleProvider({ children }: { children: ReactNode }) {
  const [url, setUrl] = useState(urlStyle)
  const [choice, setChoice] = useState<UiStyle | null>(() => {
    const kept = readItem(CHOICE_KEY)
    return isUiStyle(kept) ? kept : null
  })
  const [cached] = useState(cachedAppearance)
  const query = useQuery({
    queryKey: APPEARANCE_QUERY_KEY,
    queryFn: () => apiFetch<Appearance>('/core/appearance/'),
    staleTime: 60_000,
    retry: 1,
  })
  const answer = useMemo(() => parseAppearance(query.data), [query.data])
  const appearance = answer ?? cached ?? FALLBACK_APPEARANCE
  // A first visit (no `?ui=`, nothing cached) would draw the page in classic and swap to the real
  // look when the answer arrives; the layouts differ, so the page would remount and drop what was
  // typed. Hold the page back for the answer, at most a moment (X12.7).
  const undecided = !url && !cached && !answer && query.isPending
  const [gaveUp, setGaveUp] = useState(false)
  useEffect(() => {
    if (!undecided) return
    const timer = window.setTimeout(() => setGaveUp(true), FIRST_VISIT_WAIT_MS)
    return () => window.clearTimeout(timer)
  }, [undecided])
  const style = resolveStyle({ url, choice, appearance })
  const remembered = resolveStyle({ url: null, choice, appearance })

  useEffect(() => {
    if (answer) writeItem(APPEARANCE_KEY, JSON.stringify(answer))
  }, [answer])

  useEffect(() => {
    writeItem(STYLE_KEY, remembered)
  }, [remembered])

  useEffect(() => {
    document.documentElement.dataset.ui = style
    loadFonts([...STYLE_REGISTRY[style].fonts, ...(appearance.fonts?.[style] ?? [])])
  }, [style, appearance])

  const adopt = useCallback((saved: UiStyle | null) => {
    setChoice(saved)
    writeItem(CHOICE_KEY, saved)
  }, [])

  const choose = useCallback(
    (next: UiStyle) => {
      setUrl(null)
      writeItem(URL_STYLE_KEY, null, true)
      adopt(next)
    },
    [adopt],
  )

  const value = useMemo(
    () => ({ style, appearance, choice, choose, adopt }),
    [style, appearance, choice, choose, adopt],
  )
  return (
    <UiStyleContext.Provider value={value}>
      {undecided && !gaveUp ? null : children}
    </UiStyleContext.Provider>
  )
}
