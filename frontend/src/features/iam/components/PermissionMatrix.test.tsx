import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import type { Permission } from '../types'
import { PermissionMatrix } from './PermissionMatrix'

const p = (code: string, module: string, kind: Permission['kind'], en: string): Permission => ({
  id: code,
  code,
  module,
  kind,
  name_bn: `${en} (bn)`,
  name_en: en,
  description_bn: `${en} desc bn`,
  description_en: `${en} desc`,
  is_active: true,
})
const CATALOGUE = [
  p('page.users', 'administration', 'PAGE', 'Users'),
  p('user.manage', 'administration', 'ACTION', 'Manage users'),
  p('page.audit', 'administration', 'PAGE', 'Audit'),
  p('page.vehicles', 'registration', 'PAGE', 'Vehicles'),
  p('registration.cancel', 'registration', 'ACTION', 'Cancel'),
  p('report.revenue', 'reports', 'REPORT', 'Revenue'),
]

function Harness({ initial = [], readOnly = false }: { initial?: string[]; readOnly?: boolean }) {
  const [value, setValue] = useState<ReadonlySet<string>>(new Set(initial))
  return (
    <>
      <PermissionMatrix
        permissions={CATALOGUE}
        value={value}
        onChange={setValue}
        readOnly={readOnly}
      />
      <output data-testid="selected">{[...value].sort().join(',')}</output>
    </>
  )
}
const selected = () => screen.getByTestId('selected').textContent

describe('PermissionMatrix', () => {
  it('lays out modules as rows and kinds as columns', () => {
    renderWithProviders(<Harness />)
    const table = screen.getByRole('table')
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent?.replace('⇅', '')),
    ).toEqual(['মডিউল', 'পাতা', 'কাজ', 'তথ্যের ঘর', 'রিপোর্ট'])
    expect(within(table).getAllByRole('row')).toHaveLength(4) // header + 3 modules
  })

  it('toggles one permission and shows the description as a tooltip', async () => {
    renderWithProviders(<Harness />)
    const box = screen.getByRole('checkbox', { name: 'Users (bn)' })
    expect(box.closest('label')).toHaveAttribute('title', expect.stringContaining('desc'))
    await userEvent.click(box)
    expect(selected()).toContain('page.users')
    await userEvent.click(box)
    expect(selected()).toBe('')
  })

  it('selects everything in a row, then clears it', async () => {
    renderWithProviders(<Harness />)
    const row = screen.getByRole('button', { name: 'প্রশাসন: সব বাছাই' })
    await userEvent.click(row)
    expect(selected()).toBe('page.audit,page.users,user.manage')
    await userEvent.click(row)
    expect(selected()).toBe('')
  })

  it('selects a whole column and completes a partly selected one', async () => {
    renderWithProviders(<Harness initial={['page.users']} />)
    await userEvent.click(screen.getByRole('button', { name: 'সব পাতা বাছাই' }))
    expect(selected()).toBe('page.audit,page.users,page.vehicles')
  })

  it('leaves the master-settings rights out of select all', async () => {
    const withSettings = [
      ...CATALOGUE,
      p('settings.system', 'administration', 'ACTION', 'System settings'),
      // X10.3 audit (X3.5): the DSCC groups the list once missed
      p('settings.dscc.refund', 'administration', 'ACTION', 'Refund settings'),
      p('settings.dscc.driving', 'administration', 'ACTION', 'Driving settings'),
      p('settings.dscc.chassis', 'administration', 'ACTION', 'Chassis settings'),
    ]
    function Local() {
      const [value, setValue] = useState<ReadonlySet<string>>(new Set())
      return (
        <>
          <PermissionMatrix permissions={withSettings} value={value} onChange={setValue} />
          <output data-testid="selected">{[...value].sort().join(',')}</output>
        </>
      )
    }
    renderWithProviders(<Local />)
    await userEvent.click(screen.getByRole('button', { name: 'প্রশাসন: সব বাছাই' }))
    expect(selected()).toBe('page.audit,page.users,user.manage')
    await userEvent.click(screen.getByRole('checkbox', { name: 'System settings (bn)' }))
    expect(selected()).toContain('settings.system')
  })

  it('is read-only for users who cannot manage roles', async () => {
    renderWithProviders(<Harness initial={['page.users']} readOnly />)
    expect(screen.queryByRole('button', { name: /বাছাই/ })).toBeNull()
    for (const box of screen.getAllByRole('checkbox')) expect(box).toBeDisabled()
  })
})
