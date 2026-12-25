import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { RegistrySettings } from './components/RegistrySettings'
import { fromDraft, toDraft } from './lib/registryValue'
import SettingsHubPage from './pages/SettingsHubPage'
import type { SettingEntry } from './api/settingsApi'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn(), codes: [] as string[] }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({
  useMe: () => ({ data: { id: 'u1', is_super_admin: false, permissions: mocks.codes } }),
}))
vi.mock('@/shared/auth/useAccess', () => ({
  useAccess: () => ({
    has: (c: string) => mocks.codes.includes(c),
    hasAny: (...c: string[]) => c.some((x) => mocks.codes.includes(x)),
  }),
}))

const base = {
  default: null,
  help_bn: '',
  help_en: '',
  permission: 'x',
  choices: [] as string[],
  minimum: null,
  maximum: null,
  managed: false,
  editor: '',
  item: '',
  current: null,
  next: null,
}
const entry = (e: Partial<SettingEntry> & Pick<SettingEntry, 'key' | 'type' | 'value'>) =>
  ({
    ...base,
    owner: 'POLICE',
    group: 'fitness',
    module: 'police_fitness',
    label_bn: e.key,
    label_en: e.key,
    ...e,
  }) as SettingEntry

const SETTINGS: SettingEntry[] = [
  entry({ key: 'FITNESS_VALIDITY_MONTHS', type: 'int', value: 12 }),
  entry({ key: 'NID_AUTO_CHECK', type: 'bool', value: true }),
  entry({
    key: 'BOOKING_MODE',
    type: 'choice',
    value: 'SLOTS_OR_PROPOSE',
    group: 'assignment',
    choices: ['SLOTS_OR_PROPOSE', 'SLOTS_ONLY'],
  }),
  entry({
    key: 'DECISION_WARN_DAYS',
    type: 'json',
    item: 'int',
    value: [15, 7, 5],
    owner: 'DSCC',
    group: 'registration',
    module: 'registration',
  }),
  entry({
    key: 'CITIZEN_PORT',
    type: 'int',
    value: 8080,
    owner: 'SYSTEM',
    group: 'system',
    module: 'administration',
  }),
]

function route(owners: string[]) {
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url === '/core/settings/')
      return Promise.resolve({
        owners,
        settings: SETTINGS.filter((s) => owners.includes(s.owner)),
      })
    if (url.startsWith('/core/calendar')) return Promise.resolve({ exceptions: [] })
    return Promise.resolve([])
  })
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.codes = []
})

describe('draft conversion', () => {
  it('turns lists into one item per line and back', () => {
    const e = SETTINGS[3] as SettingEntry
    expect(toDraft(e)).toBe('15\n7\n5')
    expect(fromDraft(e, '15\n7, 3')).toEqual([15, 7, 3])
    expect(fromDraft(SETTINGS[0] as SettingEntry, '6')).toBe(6)
    expect(fromDraft(SETTINGS[1] as SettingEntry, 'false')).toBe(false)
    expect(fromDraft(SETTINGS[0] as SettingEntry, '')).toBeNaN()
  })
})

describe('RegistrySettings', () => {
  it('names the setting in the language of the page in the change window', async () => {
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(
        url === '/core/settings/'
          ? {
              owners: ['POLICE'],
              settings: [
                entry({
                  key: 'FITNESS_VALIDITY_MONTHS',
                  type: 'int',
                  value: 12,
                  label_bn: 'ফিটনেসের মেয়াদ',
                  label_en: 'Fitness validity',
                }),
              ],
            }
          : [],
      ),
    )
    renderWithProviders(<RegistrySettings module="police_fitness" />)
    await userEvent.click(await screen.findByRole('button', { name: /বদলান/ }))
    const title = await screen.findByRole('heading', { name: /ফিটনেসের মেয়াদ/ })
    expect(title).not.toHaveTextContent('Fitness validity')
  })

  it('renders the settings of one module from the registry, grouped, with their values', async () => {
    route(['POLICE'])
    renderWithProviders(<RegistrySettings module="police_fitness" />)
    expect(await screen.findByText('ফিটনেস ও পুনঃপরিদর্শন')).toBeInTheDocument()
    expect(screen.getByText('কাজ ও বুকিং')).toBeInTheDocument()
    expect(screen.getByTestId('value-FITNESS_VALIDITY_MONTHS')).toHaveTextContent('১২')
    expect(screen.getByTestId('value-NID_AUTO_CHECK')).toHaveTextContent('হ্যাঁ')
    expect(screen.getByTestId('value-BOOKING_MODE')).toHaveTextContent('স্লট অথবা নাগরিকের প্রস্তাব')
    expect(screen.queryByTestId('value-CITIZEN_PORT')).not.toBeInTheDocument()
    expect(screen.queryByTestId('value-DECISION_WARN_DAYS')).not.toBeInTheDocument()
  })

  it('changes a setting from a date through the dry run, then the real call', async () => {
    route(['POLICE'])
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string; body?: unknown }) => {
      if (url === '/core/settings/')
        return Promise.resolve({ owners: ['POLICE'], settings: SETTINGS })
      if (url.includes('/versions/'))
        return Promise.resolve({
          plan: {
            kind: 'change',
            effective_from: '2099-01-01',
            effective_to: null,
            adjusts: [],
            deletes: null,
            back_dated: false,
            open_deadlines: [],
          },
          init,
        })
      return Promise.resolve([])
    })
    renderWithProviders(<RegistrySettings module="police_fitness" />)
    const row = (await screen.findByTestId('value-FITNESS_VALIDITY_MONTHS')).closest('li')
    await userEvent.click(within(row as HTMLElement).getByRole('button', { name: /বদলান/ }))
    const input = await screen.findByLabelText('FITNESS_VALIDITY_MONTHS')
    await userEvent.clear(input)
    await userEvent.type(input, '6')
    await userEvent.type(screen.getByLabelText('কারণ'), 'নতুন নিয়ম')
    await userEvent.click(screen.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    await waitFor(() =>
      expect(
        mocks.apiFetch.mock.calls.some((c) =>
          String(c[0]).includes('FITNESS_VALIDITY_MONTHS/versions/?dry_run=true'),
        ),
      ).toBe(true),
    )
    const dry = mocks.apiFetch.mock.calls.find((c) => String(c[0]).includes('dry_run=true'))
    expect((dry?.[1] as { body: { value: number } }).body.value).toBe(6)
  })
})

// X3.5: one tab per module (before: one per owner); only changeable settings and pages make a tab
describe('SettingsHubPage tabs', () => {
  const tabs = () => screen.queryAllByRole('tab').map((t) => t.textContent)

  it('a Police admin sees only the modules of the Police settings', async () => {
    mocks.codes = ['settings.police.fitness']
    route(['POLICE'])
    renderWithProviders(<SettingsHubPage />)
    expect(await screen.findByTestId('value-FITNESS_VALIDITY_MONTHS')).toBeInTheDocument()
    expect(screen.queryByRole('tab')).not.toBeInTheDocument() // one module: no tab bar
  })

  it('shows a tab per module in the order of the modules', async () => {
    mocks.codes = ['page.settings', 'settings.police.fitness', 'settings.system']
    route(['DSCC', 'POLICE', 'SYSTEM'])
    renderWithProviders(<SettingsHubPage />)
    await screen.findByRole('tab', { name: 'পুলিশ ফিটনেস' })
    expect(tabs()).toEqual(['নিবন্ধন', 'পুলিশ ফিটনেস', 'প্রস্তুতকারক', 'অর্থ', 'প্রশাসন'])
    await userEvent.click(screen.getByRole('tab', { name: 'প্রশাসন' }))
    expect(await screen.findByTestId('value-CITIZEN_PORT')).toHaveTextContent('8080')
  })

  it('gives nothing to change to who is not an administrator', async () => {
    mocks.codes = []
    route([])
    renderWithProviders(<SettingsHubPage />)
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalled())
    expect(tabs()).toEqual([])
    expect(screen.queryByRole('button', { name: /বদলান/ })).toBeNull()
  })
})
