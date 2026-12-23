// X18 T9 (B-018): a tall dialog must fit the window and scroll, so its buttons stay reachable.
// jsdom has no layout, so this guards the classes; e2e/layout.spec.ts measures the real box.
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from './dialog'

describe('DialogContent', () => {
  it('is capped to the window height and scrolls inside', () => {
    render(
      <Dialog open>
        <DialogContent>
          <DialogTitle>Title</DialogTitle>
          <DialogDescription>Text</DialogDescription>
        </DialogContent>
      </Dialog>,
    )
    const box = screen.getByRole('dialog')
    expect(box.className).toContain('max-h-[calc(100dvh-2rem)]')
    expect(box.className).toContain('overflow-y-auto')
  })
})
