import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { I18nextProvider } from 'react-i18next'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { initI18n } from '@/shared/i18n'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { ThemeProvider } from '@/shared/theme/ThemeProvider'
import { ThemeSwitch } from '@/shared/theme/ThemeSwitch'
import { UiStyleContext, useUiStyle } from './context'
import { UiStyleProvider } from './UiStyleProvider'
import { UiStyleSwitch } from './UiStyleSwitch'
import { CHOICE_KEY, FALLBACK_APPEARANCE, STYLE_KEY, URL_STYLE_KEY, UI_STYLES } from './styles'

const i18n = initI18n()

function answer(appearance: object) {
  const calls: { url: string; method: string; body: unknown }[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input instanceof Request ? input.url : input)
      calls.push({
        url,
        method: init?.method ?? 'GET',
        body: init?.body ? JSON.parse(String(init.body)) : undefined,
      })
      const body = url.includes('/core/appearance/') ? appearance : {}
      return Promise.resolve(
        new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }),
      )
    }),
  )
  return calls
}

function show() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <QueryClientProvider client={client}>
          <UiStyleProvider>
            <UiStyleSwitch />
            <ThemeSwitch />
          </UiStyleProvider>
        </QueryClientProvider>
      </ThemeProvider>
    </I18nextProvider>,
  )
}

const ui = () => document.documentElement.dataset.ui

beforeEach(async () => {
  await i18n.changeLanguage('en')
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  sessionStorage.clear()
  window.history.replaceState({}, '', '/')
  delete document.documentElement.dataset.ui
})

describe('UiStyleProvider and the switch', () => {
  it('shows the default of the settings and saves a choice on the account', async () => {
    const calls = answer({ default: 'nothi', enabled: [...UI_STYLES], user_switch: true })
    show()
    await waitFor(() => expect(ui()).toBe('nothi'))
    expect(screen.queryByRole('radio', { name: 'Dark' })).not.toBeInTheDocument() // classic only

    await userEvent.click(screen.getByRole('radio', { name: 'Path' }))

    expect(ui()).toBe('poth')
    expect(screen.getByRole('radio', { name: 'Path' })).toHaveAttribute('aria-checked', 'true')
    expect(localStorage.getItem(CHOICE_KEY)).toBe('poth')
    await waitFor(() => expect(localStorage.getItem(STYLE_KEY)).toBe('poth'))
    const patch = calls.find((c) => c.method === 'PATCH')
    expect(patch?.url).toContain('/iam/me/preferences/')
    expect(patch?.body).toEqual({ ui_style: 'poth' })

    await userEvent.click(screen.getByRole('radio', { name: 'Classic' }))
    expect(ui()).toBe('classic')
    expect(screen.getByRole('radio', { name: 'Dark' })).toBeInTheDocument()
  })

  it('holds the page of a first visit until the answer, so it never draws classic first (X12.7)', async () => {
    answer({ default: 'poth', enabled: [...UI_STYLES], user_switch: true })
    const seen: string[] = []
    function Probe() {
      seen.push(useUiStyle().style)
      return <p>page</p>
    }
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <I18nextProvider i18n={i18n}>
        <QueryClientProvider client={client}>
          <UiStyleProvider>
            <Probe />
          </UiStyleProvider>
        </QueryClientProvider>
      </I18nextProvider>,
    )
    expect(screen.queryByText('page')).not.toBeInTheDocument()
    await screen.findByText('page')
    expect(ui()).toBe('poth')
    expect(seen).not.toContain('classic')
  })

  it('takes ?ui= for this tab only, until the user picks another', async () => {
    answer(FALLBACK_APPEARANCE)
    window.history.replaceState({}, '', '/?ui=poth')
    show()
    expect(ui()).toBe('poth')
    expect(sessionStorage.getItem(URL_STYLE_KEY)).toBe('poth')
    await waitFor(() => expect(localStorage.getItem(STYLE_KEY)).toBe('classic')) // not remembered

    await userEvent.click(screen.getByRole('radio', { name: 'City File' }))
    expect(ui()).toBe('nothi')
    expect(sessionStorage.getItem(URL_STYLE_KEY)).toBeNull()
  })

  it('drops a choice that is no longer on offer', async () => {
    localStorage.setItem(CHOICE_KEY, 'poth')
    answer({ default: 'classic', enabled: ['classic', 'nothi'], user_switch: true })
    show()
    await waitFor(() => expect(ui()).toBe('classic'))
    expect(screen.queryByRole('radio', { name: 'Path' })).not.toBeInTheDocument()
    expect(screen.getByRole('radio', { name: 'City File' })).toBeInTheDocument()
  })

  it('offers no switch when users may not choose', async () => {
    answer({ default: 'poth', enabled: [...UI_STYLES], user_switch: false })
    show()
    await waitFor(() => expect(ui()).toBe('poth'))
    expect(screen.queryByRole('radiogroup', { name: 'Look' })).not.toBeInTheDocument()
  })
})

describe('StatusChip', () => {
  it.each<ChipVariant>(['good', 'warning', 'critical', 'neutral'])(
    'says the same with the same tone in every style (%s)',
    (variant) => {
      const markup = UI_STYLES.map((style) => {
        const view = render(
          <UiStyleContext.Provider
            value={{
              style,
              appearance: FALLBACK_APPEARANCE,
              choice: null,
              choose: () => {},
              adopt: () => {},
            }}
          >
            <StatusChip variant={variant}>Active</StatusChip>
          </UiStyleContext.Provider>,
        )
        const html = view.container.innerHTML
        view.unmount()
        return html
      })
      expect(new Set(markup).size).toBe(1)
      expect(markup[0]).toContain('Active')
      expect(markup[0]).toContain(`data-variant="${variant}"`)
    },
  )
})
