import { describe, expect, it } from 'vitest'
import { contrastRatio, isHex, MIN_TEXT_CONTRAST, whiteTextRatio } from './colour'

describe('colour', () => {
  it('computes WCAG contrast ratios', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 5)
    expect(contrastRatio('#FFFFFF', '#FFFFFF')).toBeCloseTo(1, 5)
    expect(contrastRatio('#767676', '#FFFFFF')).toBeCloseTo(4.54, 2)
  })

  it('knows which zone colours keep white text legible', () => {
    for (const ok of ['#1F6FD1', '#996600', '#7B4BC4', '#0B7A7A']) {
      expect(whiteTextRatio(ok)).toBeGreaterThanOrEqual(MIN_TEXT_CONTRAST)
    }
    for (const low of ['#E09A00', '#0F9A9A', '#FFF3A0']) {
      expect(whiteTextRatio(low)).toBeLessThan(MIN_TEXT_CONTRAST)
    }
  })

  it('validates hex input', () => {
    expect(isHex('#1F6FD1')).toBe(true)
    expect(isHex('#1f6fd1')).toBe(true)
    for (const bad of ['1F6FD1', '#1F6FD', '#GGGGGG', 'blue', '']) expect(isHex(bad)).toBe(false)
    expect(whiteTextRatio('nope')).toBeNull()
  })
})
