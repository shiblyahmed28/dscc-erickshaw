import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { RegistrationAreaPanel } from './RegistrationAreaPanel'
import type { ApplicationRow } from '../types'

vi.mock('@/shared/auth/Can', () => ({
  Can: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

const APP = {
  id: 'app1',
  state: 'UNDER_DSCC_VERIFICATION',
  registration_area: 'a1',
  registration_area_name_bn: 'ধানমন্ডি',
  registration_area_name_en: 'Dhanmondi',
  registration_ward: 'w15',
  registration_ward_number: 15,
  registration_ward_overridden: true,
  can_correct_area: true, // the server's answer: this officer has an open task here
} as unknown as ApplicationRow

describe('RegistrationAreaPanel', () => {
  it('shows the area, the ward and the yellow notice when the applicant changed the ward', () => {
    renderWithProviders(<RegistrationAreaPanel app={APP} />)
    expect(screen.getByText('ধানমন্ডি')).toBeInTheDocument()
    expect(screen.getByText(/ওয়ার্ড ১৫/)).toBeInTheDocument()
    expect(screen.getByText('আবেদনকারী ওয়ার্ড বদলেছেন')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'এলাকা সংশোধন' })).toBeInTheDocument()
  })

  it('has no notice when the ward is the area ward, and no correction when refused', () => {
    renderWithProviders(
      <RegistrationAreaPanel
        app={{ ...APP, registration_ward_overridden: false, can_correct_area: false } as typeof APP}
      />,
    )
    expect(screen.queryByText('আবেদনকারী ওয়ার্ড বদলেছেন')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'এলাকা সংশোধন' })).not.toBeInTheDocument()
  })
})
