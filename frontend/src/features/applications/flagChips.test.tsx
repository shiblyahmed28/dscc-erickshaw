import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import applications from '@/locales/bn/applications.json'
import { renderWithProviders } from '@/test/utils'
import { FlagChips } from './components/Messages'

describe('the flag chips of an application (X16)', () => {
  it('shows a chassis the system does not have as a red chip, in words', () => {
    renderWithProviders(<FlagChips flags={['CHASSIS_NOT_IN_MASTER', 'QUOTA_FULL']} />)
    const chip = screen.getByText(applications.flag.CHASSIS_NOT_IN_MASTER)
    expect(chip).toHaveAttribute('data-variant', 'critical')
    // another flag stays a warning: only this one and the age check are red
    expect(screen.getByText(applications.flag.QUOTA_FULL)).toHaveAttribute(
      'data-variant',
      'warning',
    )
  })

  it('shows a dash when there is no flag', () => {
    renderWithProviders(<FlagChips flags={[]} />)
    expect(screen.getByText('—')).toBeInTheDocument()
  })
})
