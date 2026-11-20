import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { AuditDiff } from './AuditDiff'

const rowFor = (key: string) =>
  screen.getByRole('rowheader', { name: new RegExp(`^${key}`) }).closest('tr')!

describe('AuditDiff', () => {
  it('marks edited, added and removed fields as changed and leaves equal ones alone', () => {
    renderWithProviders(
      <AuditDiff
        before={{ status: 'DRAFT', same: 1, removed: 'x' }}
        after={{ status: 'ACTIVE', same: 1, added: true }}
      />,
    )
    expect(rowFor('status')).toHaveAttribute('data-changed', 'true')
    expect(rowFor('added')).toHaveAttribute('data-changed', 'true')
    expect(rowFor('removed')).toHaveAttribute('data-changed', 'true')
    expect(rowFor('same')).toHaveAttribute('data-changed', 'false')
    expect(within(rowFor('status')).getByText('DRAFT')).toBeInTheDocument()
    expect(within(rowFor('status')).getByText('ACTIVE')).toBeInTheDocument()
    expect(within(rowFor('added')).getByText('true')).toBeInTheDocument()
  })

  it('shows redacted values as "গোপন" (bn) instead of the placeholder', () => {
    renderWithProviders(<AuditDiff before={null} after={{ nid: '<redacted>', status: 'NEW' }} />)
    expect(within(rowFor('nid')).getByText('গোপন')).toBeInTheDocument()
    expect(screen.queryByText('<redacted>')).toBeNull()
  })

  it('renders nested values as JSON and nulls explicitly', () => {
    renderWithProviders(<AuditDiff before={null} after={{ meta: { a: 1 }, none: null }} />)
    expect(within(rowFor('meta')).getByText('{"a":1}')).toBeInTheDocument()
    expect(within(rowFor('none')).getByText('null')).toBeInTheDocument()
  })

  it('says so when no fields were recorded', () => {
    renderWithProviders(<AuditDiff before={null} after={null} />)
    expect(screen.getByText('কোনো ক্ষেত্র সংরক্ষিত হয়নি')).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
  })
})
