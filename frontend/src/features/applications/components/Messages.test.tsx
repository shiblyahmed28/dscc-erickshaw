import { screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { StepMessages } from './Messages'

it('brings the problems into view: they stand under a long step', () => {
  const scroll = vi.fn()
  const before = Element.prototype.scrollIntoView
  Element.prototype.scrollIntoView = scroll
  try {
    renderWithProviders(
      <StepMessages
        errors={[
          {
            code: 'GARAGE_REQUIRED',
            field: 'garage_id',
            message_bn: 'গ্যারেজ নিন',
            message_en: 'x',
          },
        ]}
        warnings={[]}
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('গ্যারেজ নিন')
    expect(scroll).toHaveBeenCalledTimes(1)
  } finally {
    Element.prototype.scrollIntoView = before
  }
})
