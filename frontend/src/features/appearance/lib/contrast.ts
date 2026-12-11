import type { ContrastRow, PairDef, TokenValues } from '../types'

const channel = (value: number): number => {
  const c = value / 255
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
}

export function luminance(colour: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(colour.slice(i, i + 2), 16))
  return 0.2126 * channel(r ?? 0) + 0.7152 * channel(g ?? 0) + 0.0722 * channel(b ?? 0)
}

/** The WCAG 2 contrast ratio, 1 to 21. The server computes the same number (`theme_tokens.ratio`)
 * and is the one that refuses to publish; this only shows it while the colours are chosen. */
export function ratio(a: string, b: string): number {
  const la = luminance(a)
  const lb = luminance(b)
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)
}

export const isHex = (value: string): boolean => /^#[0-9A-Fa-f]{6}$/.test(value)

/** The pairs with their ratio. A pair of the system's own colours is not held against the minimum
 * (see `theme_tokens.contrast_report`). */
export function contrastRows(
  pairs: PairDef[],
  tokens: TokenValues,
  defaults: TokenValues,
): ContrastRow[] {
  return pairs.map((pair) => {
    const a = String(tokens[pair.a])
    const b = String(tokens[pair.b])
    const value = isHex(a) && isHex(b) ? ratio(a, b) : 0
    const builtin = a === defaults[pair.a] && b === defaults[pair.b]
    return {
      ...pair,
      ratio: Math.round(value * 100) / 100,
      builtin,
      ok: builtin || value >= pair.minimum,
    }
  })
}
