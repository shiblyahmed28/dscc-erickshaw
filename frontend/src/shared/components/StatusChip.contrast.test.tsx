/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { contrastRatio, MIN_TEXT_CONTRAST } from '@/shared/utils/colour'
import { StatusChip, type ChipVariant } from './StatusChip'

const tokens = readFileSync(join(process.cwd(), 'src/shared/theme/tokens.css'), 'utf8')

/** B-030: chip text must stay readable on its own tint in every skin and UI style. */

function block(selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  let from = 0
  for (;;) {
    const start = tokens.indexOf(`\n${selector} {`, from)
    if (start < 0) break
    const end = tokens.indexOf('\n}', start)
    for (const m of tokens.slice(start, end).matchAll(/--([\w-]+):\s*([^;]+);/g)) {
      out[m[1]!] = m[2]!.trim()
    }
    from = end
  }
  return out
}

const rgb = (hex: string): number[] => {
  const h = hex.length === 4 ? [...hex.slice(1)].map((c) => c + c).join('') : hex.slice(1)
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16))
}
const hex = (c: number[]) =>
  `#${c.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('')}`
const mix = (a: string, b: string, share: number) =>
  hex(rgb(a).map((v, i) => v * share + rgb(b)[i]! * (1 - share)))

function colour(theme: Record<string, string>, name: string): string {
  const value = theme[name]!
  const ref = /^var\(--([\w-]+)\)$/.exec(value)
  return ref ? colour(theme, ref[1]!) : value
}

const root = block(':root')
const THEMES = {
  dscc: { ...root, ...block("html[data-skin='dscc']") },
  light: { ...root, ...block("html[data-skin='light']") },
  dark: { ...root, ...block("html[data-skin='dark']") },
  nothi: { ...root, ...block("html[data-ui='nothi']") },
  poth: { ...root, ...block("html[data-ui='poth']") },
}
const VARIANTS: ChipVariant[] = ['good', 'warning', 'critical', 'neutral']

function chipColours(variant: ChipVariant, theme: Record<string, string>) {
  const { container } = render(<StatusChip variant={variant}>x</StatusChip>)
  const classes = container.firstElementChild!.className
  const surface = colour(theme, 'surface')

  const name = /(?:^| )text-(good|warn|bad|muted)(?: |$)/.exec(classes)![1]!
  // a status colour used as text is the mix tokens.css declares for its utility; muted is plain
  const rule = new RegExp(
    `\\.text-${name} \\{\\s*color: color-mix\\(in srgb, var\\(--${name}\\) (\\d+)%, var\\(--ink\\)\\);`,
  ).exec(tokens)
  const text = rule
    ? mix(colour(theme, name), colour(theme, 'ink'), Number(rule[1]) / 100)
    : colour(theme, name)

  const tint = /(?:^| )bg-([a-z]+)(?:\/(\d+))?(?: |$)/.exec(classes)!
  const background = mix(colour(theme, tint[1]!), surface, Number(tint[2] ?? 100) / 100)
  return { text, background, surface }
}

describe('StatusChip contrast', () => {
  it.each(Object.entries(THEMES))('is readable in the %s theme', (_name, theme) => {
    const low = VARIANTS.flatMap((variant) => {
      const { text, background, surface } = chipColours(variant, theme)
      // on the chip's own tint, and as a plain message on a card
      return [background, surface].flatMap((on) => {
        const ratio = contrastRatio(text, on)
        return ratio < MIN_TEXT_CONTRAST ? [`${variant} ${text} on ${on}: ${ratio.toFixed(2)}`] : []
      })
    })
    expect(low).toEqual([])
  })
})
