import { isFontId, type FontId } from './fonts/loaders'

/** X12.1: the UI styles. The ids are the ones the API knows (`core/settings_registry.UI_STYLES`).
 * Colours, fonts and radius are CSS: `shared/theme/tokens.css` and `ui-styles.css`. */
export const UI_STYLES = ['classic', 'nothi', 'poth'] as const
export type UiStyle = (typeof UI_STYLES)[number]

interface StyleInfo {
  /** Its own page layouts (X12.3 onwards); `classic` is the look the system always had. */
  ownLayout: boolean
  /** The style's own fonts, fetched only when it is first shown (classic users download none). */
  fonts: FontId[]
}

export const STYLE_REGISTRY: Record<UiStyle, StyleInfo> = {
  classic: { ownLayout: false, fonts: [] },
  nothi: { ownLayout: true, fonts: ['tiro', 'anek', 'plex-mono'] },
  poth: { ownLayout: true, fonts: ['anek', 'noto-sans', 'archivo'] },
}

/** `GET /api/v1/core/appearance/`. */
export interface Appearance {
  default: UiStyle
  enabled: UiStyle[]
  user_switch: boolean
  /** The fonts the published look of each style names (X12.2), on top of the style's own. */
  fonts?: Partial<Record<UiStyle, FontId[]>>
}

/** Used until the server answers (and when it cannot): the settings' own defaults. */
export const FALLBACK_APPEARANCE: Appearance = {
  default: 'classic',
  enabled: [...UI_STYLES],
  user_switch: true,
}

export function isUiStyle(value: unknown): value is UiStyle {
  return typeof value === 'string' && (UI_STYLES as readonly string[]).includes(value)
}

/** The answer of the server (or of the cache), or `null` when it is not one. */
export function parseAppearance(value: unknown): Appearance | null {
  if (!value || typeof value !== 'object') return null
  const data = value as Partial<Appearance>
  if (!isUiStyle(data.default) || !Array.isArray(data.enabled)) return null
  const fonts: Partial<Record<UiStyle, FontId[]>> = {}
  for (const style of UI_STYLES) {
    const named = data.fonts?.[style]
    if (Array.isArray(named)) fonts[style] = named.filter(isFontId)
  }
  return {
    default: data.default,
    enabled: data.enabled.filter(isUiStyle),
    user_switch: data.user_switch !== false,
    fonts,
  }
}

/** Which style is shown: `?ui=` (this tab only), then the user's choice when they may choose and
 * the style is still on offer, then the default. */
export function resolveStyle({
  url,
  choice,
  appearance,
}: {
  url: UiStyle | null
  choice: UiStyle | null
  appearance: Appearance
}): UiStyle {
  if (url) return url
  if (choice && appearance.user_switch && appearance.enabled.includes(choice)) return choice
  return appearance.default
}

// ---- storage (the inline script of each index.html reads the first two before the first paint) ----

/** `?ui=` of this tab (sessionStorage). */
export const URL_STYLE_KEY = 'dscc.ui.url'
/** The style last shown without `?ui=` (localStorage). */
export const STYLE_KEY = 'dscc.ui'
export const CHOICE_KEY = 'dscc.ui.choice'
export const APPEARANCE_KEY = 'dscc.ui.appearance'

/** Storage can be missing or refuse (private windows): the style then lasts for the page only. */
export function readItem(key: string, session = false): string | null {
  try {
    return (session ? window.sessionStorage : window.localStorage).getItem(key)
  } catch {
    return null
  }
}

export function writeItem(key: string, value: string | null, session = false): void {
  try {
    const store = session ? window.sessionStorage : window.localStorage
    if (value === null) store.removeItem(key)
    else store.setItem(key, value)
  } catch {
    /* storage unavailable */
  }
}
