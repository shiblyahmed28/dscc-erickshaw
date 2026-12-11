import type { CSSProperties } from 'react'
import type { UiStyle } from '@/shared/style/styles'
import type { FontDef, ThemesResponse, TokenValues } from '../types'

/** What the shadcn variables (`--primary`, `--border`, …) are in terms of the tokens. On `:root`
 * they are resolved once for the whole page, so the preview box states them again, and they then
 * follow the colours being edited. */
const ALIASES: Record<string, string> = {
  '--background': 'var(--bg)',
  '--foreground': 'var(--ink)',
  '--card': 'var(--surface)',
  '--card-foreground': 'var(--ink)',
  '--popover': 'var(--surface)',
  '--popover-foreground': 'var(--ink)',
  '--primary': 'var(--brand)',
  '--primary-foreground': 'var(--primary-ink)',
  '--secondary': 'var(--soft)',
  '--secondary-foreground': 'var(--ink)',
  '--muted-foreground': 'var(--muted)',
  '--destructive': 'var(--accent)',
  '--border': 'var(--line)',
  '--input': 'var(--line)',
  '--ring': 'var(--accent)',
}

const stackOf = (fonts: FontDef[], id: string | number | undefined): string =>
  fonts.find((f) => f.id === id)?.stack ?? 'inherit'

/** The draft's tokens as inline CSS variables of one box. Only values the form has already checked
 * (a colour that is `#RRGGBB`, a font id from the list, a number) are written. */
export function previewVars(
  tokens: TokenValues,
  meta: Pick<ThemesResponse, 'tokens' | 'fonts' | 'base_px'>,
  style: UiStyle,
): CSSProperties {
  const vars: Record<string, string> = { ...ALIASES }
  for (const def of meta.tokens) {
    const value = tokens[def.key]
    if (def.kind === 'colour' && /^#[0-9A-Fa-f]{6}$/.test(String(value))) {
      vars[`--${def.key}`] = String(value)
    } else if (def.kind === 'font') {
      vars[`--${def.key}`] = stackOf(meta.fonts, value)
    }
  }
  vars['--radius'] = `${Number(tokens['radius'] ?? 0)}px`
  vars['--font-size-base'] =
    tokens['text-size'] === 'large'
      ? (meta.base_px['large'] ?? '17px')
      : (meta.base_px[style] ?? '15px')
  return vars as CSSProperties
}
