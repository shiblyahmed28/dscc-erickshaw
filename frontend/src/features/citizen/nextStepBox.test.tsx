import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { NextStepBox, NextStepWork } from './components/NextStepBox'
import type { NextStep } from './types'

const step = {
  code: 'BOOK_APPOINTMENT',
  title_bn: 'সময় বুক করুন',
  title_en: 'Book a time',
  text_bn: 'পরিদর্শনের সময় বুক করুন।',
  text_en: 'Book the inspection time.',
  button: { label_bn: 'বুক করুন', label_en: 'Book', target: '/applications/a1' },
  due_at: null,
  amount: null,
  appointment: null,
  blocking_party: 'CITIZEN',
} as unknown as NextStep

const before = Element.prototype.scrollIntoView
afterEach(() => {
  Element.prototype.scrollIntoView = before
})

const show = (route: string) =>
  renderWithProviders(
    <>
      <NextStepBox step={step} />
      <NextStepWork />
    </>,
    { route },
  )

it('leads to the application from another page', () => {
  show('/home')
  expect(screen.getByRole('link', { name: 'বুক করুন' })).toHaveAttribute('href', '/applications/a1')
})

it('goes down to the form on the page of the application itself', async () => {
  const scroll = vi.fn()
  Element.prototype.scrollIntoView = scroll
  show('/applications/a1')
  await userEvent.click(screen.getByRole('button', { name: 'বুক করুন' }))
  expect(scroll.mock.contexts[0]).toHaveAttribute('id', 'next-step-work')
})
