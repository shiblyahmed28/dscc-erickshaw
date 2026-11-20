/** WCAG contrast helpers: white text on a zone colour must stay legible (mirrors `core/colour.py`). */

export const MIN_TEXT_CONTRAST = 4.5
const HEX = /^#[0-9a-fA-F]{6}$/

export function isHex(value: string): boolean {
  return HEX.test(value)
}

function channel(c: number): number {
  const s = c / 255
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as [
    number,
    number,
    number,
  ]
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

/** WCAG contrast ratio (1 to 21) between two `#RRGGBB` colours. */
export function contrastRatio(a: string, b: string): number {
  const [la, lb] = [luminance(a), luminance(b)]
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)
}

export function whiteTextRatio(hex: string): number | null {
  return isHex(hex) ? contrastRatio(hex, '#FFFFFF') : null
}
