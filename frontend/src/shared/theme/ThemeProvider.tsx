import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

export const SKINS = ['dscc', 'light', 'dark'] as const
export type Skin = (typeof SKINS)[number]
export const SKIN_STORAGE_KEY = 'dscc.skin'
export const DEFAULT_SKIN: Skin = 'dscc'

export function isSkin(value: unknown): value is Skin {
  return typeof value === 'string' && (SKINS as readonly string[]).includes(value)
}

/** Reads the saved skin; any failure or unknown value falls back to the default. */
export function readStoredSkin(): Skin {
  try {
    const raw = window.localStorage.getItem(SKIN_STORAGE_KEY)
    return isSkin(raw) ? raw : DEFAULT_SKIN
  } catch {
    return DEFAULT_SKIN
  }
}

interface ThemeContextValue {
  skin: Skin
  setSkin: (skin: Skin) => void
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [skin, setSkinState] = useState<Skin>(readStoredSkin)

  useEffect(() => {
    document.documentElement.dataset.skin = skin
  }, [skin])

  const setSkin = useCallback((next: Skin) => {
    setSkinState(next)
    try {
      window.localStorage.setItem(SKIN_STORAGE_KEY, next)
    } catch {
      /* storage unavailable: keep the choice for this session only */
    }
  }, [])

  const value = useMemo(() => ({ skin, setSkin }), [skin, setSkin])
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used inside <ThemeProvider>')
  return ctx
}
