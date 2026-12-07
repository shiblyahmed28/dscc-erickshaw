import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { EMPTY_ASSIGNMENT, type AssignmentDraft, type Role } from '../types'
import { AssignmentEditor } from './AssignmentEditor'

vi.mock('@/shared/api/client', () => ({
  apiFetch: vi.fn(() =>
    Promise.resolve([
      { id: 'z1', name_bn: 'জোন-১', name_en: 'Zone 1', colour_hex: '#00aa00', area_code_bn: 'ক' },
      { id: 'z2', name_bn: 'জোন-২', name_en: 'Zone 2', colour_hex: '#aa0000', area_code_bn: 'খ' },
    ]),
  ),
}))

const role = (over: Partial<Role>): Role =>
  ({
    id: 'r1',
    code: 'driving_desk',
    name_bn: 'ড্রাইভিং ডেস্ক',
    name_en: 'Driving desk',
    is_active: true,
    default_scope_type: 'ALL',
    default_scope_ids: [],
    ...over,
  }) as Role

describe('AssignmentEditor (X10.1)', () => {
  it("pre-fills the role's default zones when the role is chosen", async () => {
    const onChange = vi.fn<(next: AssignmentDraft) => void>()
    renderWithProviders(
      <AssignmentEditor
        value={{ ...EMPTY_ASSIGNMENT }}
        onChange={onChange}
        roles={[role({ default_scope_type: 'OP_ZONE', default_scope_ids: ['z1'] })]}
        offices={[]}
      />,
    )
    await userEvent.selectOptions(screen.getByLabelText('রোল'), 'r1')
    expect(onChange).toHaveBeenLastCalledWith(
      expect.objectContaining({ role_id: 'r1', scope_type: 'OP_ZONE', scope_ids: ['z1'] }),
    )
  })

  it('lets the zones be narrowed after the pre-fill', async () => {
    const onChange = vi.fn<(next: AssignmentDraft) => void>()
    renderWithProviders(
      <AssignmentEditor
        value={{
          ...EMPTY_ASSIGNMENT,
          role_id: 'r1',
          scope_type: 'OP_ZONE',
          scope_ids: ['z1', 'z2'],
        }}
        onChange={onChange}
        roles={[role({ default_scope_type: 'OP_ZONE', default_scope_ids: ['z1', 'z2'] })]}
        offices={[]}
      />,
    )
    await userEvent.click(await screen.findByRole('checkbox', { name: /জোন-২/ }))
    expect(onChange).toHaveBeenLastCalledWith(expect.objectContaining({ scope_ids: ['z1'] }))
  })
})
