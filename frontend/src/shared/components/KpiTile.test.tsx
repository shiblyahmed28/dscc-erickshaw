import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { KpiTile } from './KpiTile'

describe('KpiTile', () => {
  // the faded white on the brand colour measured 4.32 : 1 at 13px (axe, police dashboard)
  it('writes the label and the note of a highlighted tile at full strength', () => {
    render(<KpiTile hero label="Waiting" value="3" delta="1 unassigned" />)
    for (const text of ['Waiting', '1 unassigned']) {
      const element = screen.getByText(text).closest('div')!
      expect(element.className).toContain('text-primary-foreground')
      expect(element.className).not.toMatch(/text-white\/\d/)
    }
  })
})
