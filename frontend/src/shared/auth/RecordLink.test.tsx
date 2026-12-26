import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { RecordLink } from './RecordLink'

const mocks = vi.hoisted(() => ({ me: { data: undefined as unknown, isError: false } }))
vi.mock('./useMe', () => ({ useMe: () => mocks.me }))
const holds = (...permissions: string[]) => {
  mocks.me = { data: { permissions, scopes: {}, all_scope_codes: [] }, isError: false }
}

describe('RecordLink (B-144)', () => {
  it('is a link for someone who may open the record', () => {
    holds('page.vehicles')
    renderWithProviders(<RecordLink to="/vehicles/v1">DHAKA-1</RecordLink>)
    expect(screen.getByRole('link', { name: 'DHAKA-1' })).toHaveAttribute('href', '/vehicles/v1')
  })

  it('is plain text for a report viewer, who would only get "403"', () => {
    holds('page.reports')
    renderWithProviders(
      <RecordLink to="/vehicles/v1" className="font-semibold underline after:absolute">
        DHAKA-1
      </RecordLink>,
    )
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    expect(screen.getByText('DHAKA-1')).toHaveClass('font-semibold', { exact: true })
  })
})
