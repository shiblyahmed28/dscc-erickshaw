/** The bundled fonts a style or an administrator's published look may use (X12.2). The ids are the
 * ones `core/theme_tokens.FONTS` allows. Each is fetched once, when first needed; `hind` is the
 * classic font and always loaded (`tokens.css`). */
export const FONT_IDS = ['hind', 'anek', 'noto-sans', 'tiro', 'plex-mono', 'archivo'] as const
export type FontId = (typeof FONT_IDS)[number]

const LOADERS: Record<FontId, () => Promise<unknown>> = {
  hind: () => Promise.resolve(),
  anek: () => import('./anek'),
  'noto-sans': () => import('./noto-sans'),
  tiro: () => import('./tiro'),
  'plex-mono': () => import('./plex-mono'),
  archivo: () => import('./archivo'),
}

export function isFontId(value: unknown): value is FontId {
  return typeof value === 'string' && (FONT_IDS as readonly string[]).includes(value)
}

export function loadFonts(ids: readonly string[]): void {
  for (const id of ids) if (isFontId(id)) void LOADERS[id]()
}
