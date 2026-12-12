import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import bn from '@/locales/bn/tags.json'
import { renderWithProviders } from '@/test/utils'
import { PlateResult } from './PlatesTab'

const base = {
  level: 'QR_ONLY',
  rfid_checked: false,
  ok: true,
  reason: '',
  reason_text: {},
  retry: false,
  smart: true,
  old_plate: false,
  chip_required: false,
  registration: { registration_no: 'DHK-001', plate_no_bn: 'ঢাকা মেট্রো ১' },
  legs: {},
}

describe('PlateResult', () => {
  it('says RFID was not checked when only the QR was read', () => {
    renderWithProviders(<PlateResult check={base} />)
    expect(screen.getByTestId('plate-result')).toBeInTheDocument()
    expect(screen.getByText('DHK-001')).toBeInTheDocument()
    expect(screen.getByText(bn.plates.rfidNotChecked)).toBeInTheDocument()
  })

  it('shows the level and the reason of a failed leg', () => {
    renderWithProviders(
      <PlateResult
        check={{ ...base, level: 'QR_NFC', rfid_checked: true, ok: false, reason: 'TAG_BLOCKED' }}
      />,
    )
    expect(screen.getByText(bn.plates.level.QR_NFC)).toBeInTheDocument()
    expect(screen.getByText(bn.reason.TAG_BLOCKED)).toBeInTheDocument()
    expect(screen.queryByText(bn.plates.rfidNotChecked)).toBeNull()
  })
})
