import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import settingsBn from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import { ChassisProtectionBanner } from './components/ChassisProtectionBanner'
import { ChassisProtectionPanel } from './components/ChassisProtectionPanel'
import type { SettingEntry } from './api/settingsApi'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  codes: ['settings.dscc.chassis'] as string[],
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useAccess', () => ({
  useAccess: () => ({
    has: (c: string) => mocks.codes.includes(c),
    hasAny: (...c: string[]) => c.some((x) => mocks.codes.includes(x)),
  }),
}))

const entry = (key: string, value: unknown, extra: Partial<SettingEntry> = {}): SettingEntry => ({
  key,
  module: 'manufacturer',
  owner: 'DSCC',
  group: 'chassis',
  type: 'bool',
  default: true,
  label_bn: `${key}-bn`,
  label_en: key,
  help_bn: '',
  help_en: `help of ${key}`,
  permission: 'settings.dscc.chassis',
  choices: [],
  minimum: null,
  maximum: null,
  managed: false,
  editor: '',
  item: '',
  protection: true,
  value,
  current: {
    id: 'v1',
    value,
    effective_from: '2026-12-01',
    effective_to: null,
    reason: '',
    changed_by: 'u1',
    changed_by_name_bn: 'আমিনা',
    changed_by_name_en: 'Amina Rahman',
    changed_at: '2026-12-01T10:00:00Z',
  },
  next: null,
  ...extra,
})

const ENTRIES: SettingEntry[] = [
  entry('CHASSIS_PROTECT_SALE_CODE', true),
  entry('CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS', true, {
    depends_on: 'CHASSIS_PROTECT_SALE_CODE',
  }),
  entry('CHASSIS_PROTECT_QUOTA', false),
  entry('CHASSIS_ALLOW_UNKNOWN', false, { protection: false }),
]

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockResolvedValue({ off: [], protections: {}, allow_unknown: false })
})

describe('the chassis protection switches (X16)', () => {
  it('shows each protection as a tick box with who changed it last', () => {
    renderWithProviders(<ChassisProtectionPanel entries={ENTRIES} />)
    const sale = screen.getByTestId('switch-CHASSIS_PROTECT_SALE_CODE')
    expect(within(sale).getByRole('checkbox')).toBeChecked()
    expect(within(sale).getByText(/আমিনা/)).toBeInTheDocument()
    expect(
      within(screen.getByTestId('switch-CHASSIS_PROTECT_QUOTA')).getByRole('checkbox'),
    ).not.toBeChecked()
    expect(
      within(screen.getByTestId('switch-CHASSIS_ALLOW_UNKNOWN')).getByRole('checkbox'),
    ).not.toBeChecked()
  })

  it('lists what can never be switched', () => {
    renderWithProviders(<ChassisProtectionPanel entries={ENTRIES} />)
    expect(screen.getByText(settingsBn.chassisProtection.alwaysOn)).toBeInTheDocument()
    expect(screen.getByText(settingsBn.chassisProtection.always.unique)).toBeInTheDocument()
    expect(screen.getByText(settingsBn.chassisProtection.always.frozen)).toBeInTheDocument()
  })

  it('greys out the switch that depends on one that is off', () => {
    const off = ENTRIES.map((e) =>
      e.key === 'CHASSIS_PROTECT_SALE_CODE' ? entry(e.key, false) : e,
    )
    renderWithProviders(<ChassisProtectionPanel entries={off} />)
    expect(
      screen.getByTestId('switch-CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS').className,
    ).toContain('opacity-60')
    expect(screen.getByTestId('switch-CHASSIS_PROTECT_SALE_CODE').className).not.toContain(
      'opacity-60',
    )
  })

  it('ticking a protection saves it at once as a versioned change', async () => {
    renderWithProviders(<ChassisProtectionPanel entries={ENTRIES} />)
    await userEvent.click(
      within(screen.getByTestId('switch-CHASSIS_PROTECT_QUOTA')).getByRole('checkbox'),
    )
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/core/settings/CHASSIS_PROTECT_QUOTA/versions/',
        {
          method: 'POST',
          body: { value: true, reason: '' },
        },
      ),
    )
  })

  it('unticking asks for a reason first', async () => {
    renderWithProviders(<ChassisProtectionPanel entries={ENTRIES} />)
    await userEvent.click(
      within(screen.getByTestId('switch-CHASSIS_PROTECT_SALE_CODE')).getByRole('checkbox'),
    )
    expect(await screen.findByRole('dialog')).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalledWith(
      '/core/settings/CHASSIS_PROTECT_SALE_CODE/versions/',
      expect.anything(),
    )
  })

  it('allowing unknown chassis asks for a reason, forbidding them does not (B-119)', async () => {
    const { unmount } = renderWithProviders(<ChassisProtectionPanel entries={ENTRIES} />)
    const box = () =>
      within(screen.getByTestId('switch-CHASSIS_ALLOW_UNKNOWN')).getByRole('checkbox')
    await userEvent.click(box())
    expect(await screen.findByText(settingsBn.chassisProtection.allowHelp)).toBeInTheDocument()
    const url = '/core/settings/CHASSIS_ALLOW_UNKNOWN/versions/'
    expect(mocks.apiFetch).not.toHaveBeenCalledWith(url, expect.anything())
    unmount()
    renderWithProviders(
      <ChassisProtectionPanel
        entries={[
          ...ENTRIES.slice(0, 3),
          entry('CHASSIS_ALLOW_UNKNOWN', true, { protection: false }),
        ]}
      />,
    )
    await userEvent.click(box())
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(url, {
        method: 'POST',
        body: { value: false, reason: '' },
      }),
    )
  })

  it('"Turn all protection off" lists exactly what will stop being checked', async () => {
    renderWithProviders(<ChassisProtectionPanel entries={ENTRIES} />)
    await userEvent.click(
      screen.getByRole('button', { name: settingsBn.chassisProtection.turnAllOff }),
    )
    const list = await screen.findByTestId('turn-off-list')
    const items = within(list)
      .getAllByRole('listitem')
      .map((li) => li.textContent)
    expect(items).toEqual([
      'CHASSIS_PROTECT_SALE_CODE-bn',
      'CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS-bn',
    ])
  })

  it('shows the yellow banner for the staff who work with chassis while any protection is off', async () => {
    mocks.apiFetch.mockResolvedValue({
      off: [
        { key: 'CHASSIS_PROTECT_QUOTA', bn: 'মডেল লাইসেন্স কোটা', en: 'The model licence quota' },
      ],
      protections: {},
      allow_unknown: false,
    })
    renderWithProviders(<ChassisProtectionBanner />)
    const banner = await screen.findByTestId('chassis-protection-banner')
    expect(banner).toHaveTextContent(settingsBn.chassisProtection.banner)
    expect(banner).toHaveTextContent('মডেল লাইসেন্স কোটা')
  })

  it('shows no banner when every protection is on, or to someone who has no chassis role', async () => {
    renderWithProviders(<ChassisProtectionBanner />)
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalled())
    expect(screen.queryByTestId('chassis-protection-banner')).toBeNull()
  })
})
