import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import i18n, { LANG_STORAGE_KEY } from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import { LanguageSwitch } from './LanguageSwitch'

describe('LanguageSwitch', () => {
  it('switches language, <html lang> and persists the choice', async () => {
    renderWithProviders(<LanguageSwitch />)
    expect(screen.getByRole('radio', { name: 'বাং' })).toBeChecked()

    await userEvent.click(screen.getByRole('radio', { name: 'EN' }))
    expect(i18n.language).toBe('en')
    expect(document.documentElement.lang).toBe('en')
    expect(window.localStorage.getItem(LANG_STORAGE_KEY)).toBe('en')

    await userEvent.click(screen.getByRole('radio', { name: 'বাং' }))
    expect(i18n.language).toBe('bn')
    expect(document.documentElement.lang).toBe('bn')
  })
})
