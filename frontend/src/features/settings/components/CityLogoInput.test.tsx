import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { CityLogoInput } from './CityLogoInput'

describe('CityLogoInput (X2.5)', () => {
  it('says the bundled logo is in use and offers no reset when nothing is uploaded', () => {
    renderWithProviders(<CityLogoInput label="লোগো" draft="" onChange={vi.fn()} />)
    expect(screen.getByTestId('logo-state')).toHaveTextContent('সিস্টেমের নিজস্ব লোগো')
    expect(screen.queryByRole('button', { name: /নিজস্ব লোগো ব্যবহার/ })).toBeNull()
  })

  it('names the chosen file and goes back to the bundled logo on request', async () => {
    const onChange = vi.fn()
    renderWithProviders(<CityLogoInput label="লোগো" draft="3f2a" onChange={onChange} />)
    expect(screen.getByTestId('logo-state')).toHaveTextContent('3f2a')
    await userEvent.click(screen.getByRole('button', { name: /নিজস্ব লোগো ব্যবহার/ }))
    expect(onChange).toHaveBeenCalledWith('')
  })
})
