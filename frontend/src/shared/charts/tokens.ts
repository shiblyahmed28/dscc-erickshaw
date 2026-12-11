export interface ChartTokens {
  ink: string
  muted: string
  line: string
  surface: string
  brand: string
  accent: string
}

const FALLBACK: ChartTokens = {
  ink: '#10231b',
  muted: '#5a6b63',
  line: '#dbe4df',
  surface: '#ffffff',
  brand: '#006a4e',
  accent: '#d62839',
}

/** Reads the current theme's CSS variables (charts never hard-code a colour). */
export function readChartTokens(el: Element = document.documentElement): ChartTokens {
  if (typeof getComputedStyle === 'undefined') return FALLBACK
  const css = getComputedStyle(el)
  const pick = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback
  return {
    ink: pick('--ink', FALLBACK.ink),
    muted: pick('--muted', FALLBACK.muted),
    line: pick('--line', FALLBACK.line),
    surface: pick('--surface', FALLBACK.surface),
    // a style may colour its charts differently from its brand (nothi: ink, X12.4)
    brand: pick('--chart-main', pick('--brand', FALLBACK.brand)),
    accent: pick('--accent', FALLBACK.accent),
  }
}
