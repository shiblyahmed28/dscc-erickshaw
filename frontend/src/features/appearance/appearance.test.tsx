import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import { contrastRows, isHex, ratio } from './lib/contrast'
import { previewVars } from './lib/previewVars'
import AppearancePage from './pages/AppearancePage'
import type { ThemesResponse } from './types'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  codes: ['appearance.manage', 'appearance.publish'],
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useAccess', () => ({
  useAccess: () => ({
    has: (c: string) => mocks.codes.includes(c),
    hasAny: (...c: string[]) => c.some((x) => mocks.codes.includes(x)),
  }),
}))

const POTH = {
  bg: '#F4F3EF',
  surface: '#FFFFFF',
  ink: '#121418',
  muted: '#5B6069',
  line: '#E3E0D8',
  soft: '#EDEBE5',
  top: '#121418',
  'top-ink': '#E9E7E1',
  side: '#121418',
  'side-ink': '#E9E7E1',
  'side-active': '#33363E',
  brand: '#121418',
  'primary-ink': '#FFFFFF',
  signal: '#FFC629',
  'signal-ink': '#121418',
  accent: '#CF3D29',
  good: '#2447C9',
  warn: '#8F5A00',
  bad: '#CF3D29',
  radius: 4,
  'font-head': 'anek',
  'font-sans': 'noto-sans',
  'font-num': 'archivo',
  'text-size': 'normal',
}
const colour = (key: string, label: string) => ({
  key,
  kind: 'colour',
  group: 'base',
  label_bn: label,
  label_en: label,
  hint_bn: '',
  hint_en: '',
})
const META = {
  tokens: [
    colour('bg', 'Page background'),
    colour('surface', 'Card'),
    colour('ink', 'Text'),
    colour('muted', 'Muted text'),
    colour('top', 'Top bar'),
    colour('top-ink', 'Top bar text'),
    colour('side', 'Side menu'),
    colour('side-ink', 'Side menu text'),
    colour('side-active', 'Side menu current'),
    colour('brand', 'Main button'),
    colour('primary-ink', 'Main button text'),
    colour('signal', 'Signal'),
    colour('signal-ink', 'Signal text'),
    colour('good', 'Approved'),
    colour('warn', 'In progress'),
    colour('bad', 'Rejected'),
    {
      key: 'radius',
      kind: 'radius',
      group: 'shape',
      label_bn: 'Corners',
      label_en: 'Corner radius',
      hint_bn: '',
      hint_en: '',
    },
    {
      key: 'font-head',
      kind: 'font',
      group: 'font',
      label_bn: 'Head',
      label_en: 'Heading font',
      hint_bn: '',
      hint_en: '',
    },
    {
      key: 'text-size',
      kind: 'size',
      group: 'font',
      label_bn: 'Size',
      label_en: 'Text size',
      hint_bn: '',
      hint_en: '',
    },
  ],
  fonts: [
    {
      id: 'anek',
      label_bn: 'Anek',
      label_en: 'Anek Bangla',
      stack: "'Anek Bangla Variable', sans-serif",
    },
    { id: 'tiro', label_bn: 'Tiro', label_en: 'Tiro Bangla', stack: "'Tiro Bangla', serif" },
  ],
  pairs: [
    {
      id: 'ink-bg',
      a: 'ink',
      b: 'bg',
      minimum: 4.5,
      label_bn: 'Text / background',
      label_en: 'Text / background',
    },
    {
      id: 'primary-brand',
      a: 'primary-ink',
      b: 'brand',
      minimum: 4.5,
      label_bn: 'Button',
      label_en: 'Button text / button',
    },
  ],
  radius_max: 18,
  base_px: { classic: '15px', nothi: '15.5px', poth: '15.5px', large: '17px' },
  defaults: { classic: POTH, nothi: POTH, poth: POTH },
  styles: {
    classic: { published: null, draft: null },
    nothi: { published: null, draft: null },
    poth: { published: null, draft: null },
  },
} as unknown as ThemesResponse

const row = (over: object = {}) => ({
  id: 'd1',
  style: 'poth',
  status: 'DRAFT',
  version: null,
  tokens: POTH,
  based_on_version: null,
  published_at: null,
  published_by: null,
  updated_at: '2026-12-12T00:00:00Z',
  contrast: [],
  ...over,
})

beforeEach(async () => {
  await i18n.changeLanguage('en')
  mocks.apiFetch.mockReset()
  mocks.codes = ['appearance.manage', 'appearance.publish']
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url === '/core/appearance/themes/') return Promise.resolve(META)
    if (url.endsWith('/history/'))
      return Promise.resolve({
        versions: [
          row({
            id: 'v1',
            status: 'PUBLISHED',
            version: 1,
            published_by: 'Admin',
            published_at: '2026-12-11T10:00:00Z',
          }),
        ],
      })
    return Promise.resolve(row())
  })
})

describe('contrast', () => {
  it('matches the known ratios', () => {
    expect(ratio('#000000', '#FFFFFF')).toBeCloseTo(21, 1)
    expect(ratio('#767676', '#FFFFFF')).toBeCloseTo(4.54, 1)
    expect(ratio('#777777', '#FFFFFF')).toBeCloseTo(4.48, 1)
    expect(isHex('#12345G')).toBe(false)
  })

  it("does not hold the system's own pair against the minimum, but any change is held", () => {
    const own = contrastRows(META.pairs, { ...POTH, ink: '#BBBBBB', bg: '#FFFFFF' }, POTH)
    expect(own.find((r) => r.id === 'ink-bg')?.ok).toBe(false)
    const shipped = contrastRows(META.pairs, POTH, POTH)
    expect(shipped.every((r) => r.ok)).toBe(true)
  })

  it('writes only checked values into the preview box', () => {
    const vars = previewVars({ ...POTH, bg: 'red;}', radius: 9 }, META, 'poth') as Record<
      string,
      string
    >
    expect(vars['--bg']).toBeUndefined()
    expect(vars['--ink']).toBe('#121418')
    expect(vars['--radius']).toBe('9px')
    expect(vars['--font-head']).toContain('Anek Bangla')
    expect(vars['--font-size-base']).toBe('15.5px')
  })
})

describe('the appearance editor', () => {
  it('shows the contrast and blocks publishing while text cannot be read', async () => {
    renderWithProviders(<AppearancePage />)
    const publish = await screen.findByRole('button', { name: 'Publish' })
    expect(publish).toBeEnabled()

    const ink = screen.getByRole('textbox', { name: 'Text (hex)' })
    await userEvent.clear(ink)
    await userEvent.type(ink, '#F0F0F0')

    const list = screen.getByRole('list', { name: /Can it be read/ })
    const pair = within(list)
      .getAllByRole('listitem')
      .find((li) => li.dataset['pair'] === 'ink-bg')
    expect(pair?.dataset['ok']).toBe('false')
    expect(publish).toBeDisabled()
    expect(screen.getByText(/cannot be read/)).toBeInTheDocument()
  })

  it('takes a colour only when it is a full #RRGGBB', async () => {
    renderWithProviders(<AppearancePage />)
    const box = await screen.findByRole('textbox', { name: 'Page background (hex)' })
    await userEvent.clear(box)
    await userEvent.type(box, '#12')
    expect(box).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText('Page background')).toHaveValue('#f4f3ef') // the picker kept the last good value
    await userEvent.type(box, '3456')
    expect(box).toHaveAttribute('aria-invalid', 'false')
    expect(screen.getByLabelText('Page background')).toHaveValue('#123456')
  })

  it('saves the draft, then publishes the draft it just saved', async () => {
    renderWithProviders(<AppearancePage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Publish' }))
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Publish' })).toBeEnabled())
    const calls = mocks.apiFetch.mock.calls.map((c) => `${c[1]?.method ?? 'GET'} ${c[0]}`)
    const put = calls.indexOf('PUT /core/appearance/themes/poth/draft/')
    const post = calls.indexOf('POST /core/appearance/themes/poth/publish/')
    expect(put).toBeGreaterThan(-1)
    expect(post).toBeGreaterThan(put)
  })

  it('hides nothing but disables publishing for who may only edit', async () => {
    mocks.codes = ['appearance.manage']
    renderWithProviders(<AppearancePage />)
    expect(await screen.findByRole('button', { name: 'Publish' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Keep as draft' })).toBeEnabled()
  })

  it('resets to the defaults and restores an earlier version into the form', async () => {
    renderWithProviders(<AppearancePage />)
    const bg = await screen.findByRole('textbox', { name: 'Page background (hex)' })
    await userEvent.clear(bg)
    await userEvent.type(bg, '#ABCDEF')
    await userEvent.click(screen.getByRole('button', { name: 'Back to the defaults' }))
    expect(bg).toHaveValue('#F4F3EF')

    mocks.apiFetch.mockImplementation((url: string) => {
      if (url === '/core/appearance/themes/') return Promise.resolve(META)
      if (url.endsWith('/history/'))
        return Promise.resolve({
          versions: [
            row({
              id: 'v1',
              status: 'ARCHIVED',
              version: 1,
              published_by: 'Admin',
              published_at: '2026-12-11T10:00:00Z',
            }),
          ],
        })
      return Promise.resolve(row({ tokens: { ...POTH, bg: '#E0E0E0' }, based_on_version: 1 }))
    })
    await userEvent.click(screen.getByRole('button', { name: 'Version history' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Restore as draft' }))
    await waitFor(() => expect(bg).toHaveValue('#E0E0E0'))
  })
})
