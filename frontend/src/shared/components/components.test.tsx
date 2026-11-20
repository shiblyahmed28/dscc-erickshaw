import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import i18n from '@/shared/i18n'
import { ConfirmDialog } from './ConfirmDialog'
import { KpiTile } from './KpiTile'
import { PlateBadge } from './PlateBadge'
import { StatusChip } from './StatusChip'
import { ZoneSwatch } from './ZoneSwatch'

describe('KpiTile', () => {
  it('renders label, value, delta and tag', () => {
    renderWithProviders(
      <KpiTile label="নিবন্ধিত" value="১২,৮৪৭" delta="+৩%" deltaTone="up" tag="নমুনা" />,
    )
    expect(screen.getByText('নিবন্ধিত')).toBeInTheDocument()
    expect(screen.getByText('১২,৮৪৭')).toBeInTheDocument()
    expect(screen.getByText('+৩%')).toHaveClass('text-good')
    expect(screen.getByText('নমুনা')).toBeInTheDocument()
  })

  it('is a button only when clickable', async () => {
    const onClick = vi.fn()
    const { rerender } = renderWithProviders(<KpiTile label="A" value="1" />)
    expect(screen.queryByRole('button')).toBeNull()
    rerender(<KpiTile label="A" value="1" onClick={onClick} />)
    await userEvent.click(screen.getByRole('button'))
    expect(onClick).toHaveBeenCalledOnce()
  })
})

describe('StatusChip', () => {
  it.each(['good', 'warning', 'critical', 'neutral'] as const)(
    'renders %s with text',
    (variant) => {
      renderWithProviders(<StatusChip variant={variant}>চালু</StatusChip>)
      const chip = screen.getByText('চালু')
      expect(chip).toHaveAttribute('data-variant', variant)
    },
  )
})

describe('ZoneSwatch and PlateBadge', () => {
  it('ZoneSwatch uses the zone colour passed in', () => {
    renderWithProviders(<ZoneSwatch colour="#1f6fd1" code="ক" />)
    expect(screen.getByText('ক')).toHaveStyle({ backgroundColor: '#1f6fd1' })
  })

  it('PlateBadge formats in the current language on the zone colour', async () => {
    const plate = {
      areaBn: 'ঢাকা দক্ষিণ-গ',
      areaEn: 'Dhaka South-GA',
      serial: 42,
      colour: '#7b4bc4',
    }
    renderWithProviders(<PlateBadge {...plate} />)
    const badge = screen.getByText('ঢাকা দক্ষিণ-গ-০০৪২')
    expect(badge).toHaveStyle({ backgroundColor: '#7b4bc4' })
    await i18n.changeLanguage('en')
    expect(await screen.findByText('Dhaka South-GA-0042')).toBeInTheDocument()
  })
})

describe('ConfirmDialog', () => {
  it('requires a reason before confirming when asked', async () => {
    const onConfirm = vi.fn()
    renderWithProviders(
      <ConfirmDialog
        open
        title="প্রত্যাখ্যান"
        requireReason
        onConfirm={onConfirm}
        onCancel={() => {}}
      />,
    )
    const confirm = screen.getByRole('button', { name: 'নিশ্চিত করুন' })
    expect(confirm).toBeDisabled()
    await userEvent.type(screen.getByLabelText('কারণ'), 'ভুল তথ্য')
    expect(confirm).toBeEnabled()
    await userEvent.click(confirm)
    expect(onConfirm).toHaveBeenCalledWith('ভুল তথ্য')
  })
})
