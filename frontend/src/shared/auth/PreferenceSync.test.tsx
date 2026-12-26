import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { LanguageSwitch } from '@/shared/i18n/LanguageSwitch'
import i18n from '@/shared/i18n'
import { ThemeSwitch } from '@/shared/theme/ThemeSwitch'
import { renderWithProviders } from '@/test/utils'
import { PreferenceSync } from './PreferenceSync'

const mocks = vi.hoisted(() => ({
  me: { data: undefined as unknown },
  apiFetch: vi.fn(),
}))

vi.mock('./useMe', () => ({ useMe: () => mocks.me }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const ME = {
  id: 'u1',
  email: 'o@dscc.local',
  preferred_language: 'EN',
  preferred_theme: 'DARK',
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue({ ...ME })
  mocks.me.data = ME
})

describe('PreferenceSync', () => {
  it('adopts the server preference without writing the stale local value back', async () => {
    renderWithProviders(<PreferenceSync />)
    await waitFor(() => expect(i18n.language).toBe('en'))
    await waitFor(() => expect(document.documentElement.dataset.skin).toBe('dark'))
    await new Promise((r) => setTimeout(r, 50))
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('pushes a later local change once', async () => {
    renderWithProviders(
      <>
        <PreferenceSync />
        <LanguageSwitch />
        <ThemeSwitch />
      </>,
    )
    await waitFor(() => expect(i18n.language).toBe('en'))
    await userEvent.click(screen.getByRole('radio', { name: 'Light' }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(1))
    expect(mocks.apiFetch).toHaveBeenCalledWith('/iam/me/preferences/', {
      method: 'PATCH',
      body: { preferred_language: 'EN', preferred_theme: 'LIGHT' },
      keepalive: true, // the tab may be closed right after the click
    })
  })

  it('saves two quick changes in their order, the last one last', async () => {
    let finishFirst: (me: unknown) => void = () => {}
    mocks.apiFetch.mockImplementationOnce(() => new Promise((resolve) => (finishFirst = resolve)))
    renderWithProviders(
      <>
        <PreferenceSync />
        <LanguageSwitch />
      </>,
    )
    await waitFor(() => expect(i18n.language).toBe('en'))
    await userEvent.click(screen.getByRole('radio', { name: 'বাং' }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(1))
    await userEvent.click(screen.getByRole('radio', { name: 'EN' }))
    await new Promise((r) => setTimeout(r, 30))
    expect(mocks.apiFetch).toHaveBeenCalledTimes(1) // waits for the first
    finishFirst({ ...ME })
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(2))
    const body = (call: number) => (mocks.apiFetch.mock.calls[call]?.[1] as { body: unknown }).body
    expect(body(0)).toMatchObject({ preferred_language: 'BN' })
    expect(body(1)).toMatchObject({ preferred_language: 'EN' })
  })

  it('does nothing before the user is loaded', async () => {
    mocks.me.data = undefined
    renderWithProviders(<PreferenceSync />)
    await new Promise((r) => setTimeout(r, 30))
    expect(mocks.apiFetch).not.toHaveBeenCalled()
    expect(i18n.language).toBe('bn')
  })
})
