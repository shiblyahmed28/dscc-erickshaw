import { createContext, useContext } from 'react'
import { FALLBACK_APPEARANCE, type Appearance, type UiStyle } from './styles'

export interface UiStyleValue {
  /** The style on screen. */
  style: UiStyle
  appearance: Appearance
  /** The user's own choice; `null` follows the default. */
  choice: UiStyle | null
  /** The user picks a style: it takes over from `?ui=`. */
  choose: (next: UiStyle) => void
  /** The choice saved on the account, as the server gives it. */
  adopt: (saved: UiStyle | null) => void
}

/** Without a provider (a component on its own, as in most tests) everything is classic. */
export const UiStyleContext = createContext<UiStyleValue>({
  style: 'classic',
  appearance: FALLBACK_APPEARANCE,
  choice: null,
  choose: () => {},
  adopt: () => {},
})

export function useUiStyle(): UiStyleValue {
  return useContext(UiStyleContext)
}
