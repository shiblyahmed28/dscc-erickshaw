import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { ThemeProvider, readStoredSkin, SKIN_STORAGE_KEY, useTheme } from './ThemeProvider'
import { ThemeSwitch } from './ThemeSwitch'

function Show() {
  const { skin } = useTheme()
  return <span data-testid="skin">{skin}</span>
}

describe('ThemeProvider', () => {
  it('defaults to dscc and sets data-skin on <html>', () => {
    render(
      <ThemeProvider>
        <Show />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('skin')).toHaveTextContent('dscc')
    expect(document.documentElement.dataset.skin).toBe('dscc')
  })

  it('persists the chosen skin', async () => {
    renderWithProviders(<ThemeSwitch />)
    await userEvent.click(screen.getByRole('radio', { name: 'ডার্ক' }))
    expect(document.documentElement.dataset.skin).toBe('dark')
    expect(window.localStorage.getItem(SKIN_STORAGE_KEY)).toBe('dark')
  })

  it('restores a saved skin', () => {
    window.localStorage.setItem(SKIN_STORAGE_KEY, 'light')
    expect(readStoredSkin()).toBe('light')
  })

  it('falls back to dscc for a bad stored value', () => {
    window.localStorage.setItem(SKIN_STORAGE_KEY, 'neon')
    expect(readStoredSkin()).toBe('dscc')
  })

  it('falls back to dscc when localStorage throws', () => {
    const spy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    expect(readStoredSkin()).toBe('dscc')
    spy.mockRestore()
  })

  it('useTheme outside the provider throws', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => act(() => void render(<Show />))).toThrow()
    spy.mockRestore()
  })
})
