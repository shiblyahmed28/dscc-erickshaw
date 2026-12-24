import { useState } from 'react'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import { BlockForm } from './components/BlockForm'
import { SortableList } from './components/fields'
import HomepageManagementPage from './pages/HomepageManagementPage'
import type { BlockData, HomeMedia, Options, Overview } from './types'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  codes: ['homepage.manage', 'homepage.publish'],
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch, apiUrl: (p: string) => p }))
vi.mock('@/shared/auth/useAccess', () => ({
  useAccess: () => ({
    has: (c: string) => mocks.codes.includes(c),
    hasAny: (...c: string[]) => c.some((x) => mocks.codes.includes(x)),
  }),
}))

const OPTIONS: Options = {
  block_types: ['TEXT', 'STEPS', 'FEE_TABLE'],
  colours: ['green', 'blue'],
  icons: ['erickshaw', 'info'],
  actors: ['you', 'dscc'],
  screens: ['signup', 'form'],
  menus: ['TOP', 'FOOTER', 'BOTH', 'NONE'],
  fee_codes: [
    { code: 'FORM', name_bn: 'ফর্ম ফি', name_en: 'Form fee', amount: '100.00' },
    { code: 'FITNESS', name_bn: 'ফিটনেস ফি', name_en: 'Fitness fee', amount: '1000.00' },
  ],
}

function overview(over: Partial<Overview> = {}): Overview {
  return {
    pages: [
      {
        id: 'p1',
        slug: 'home',
        kind: 'HOME',
        title_bn: 'হোম',
        title_en: 'Home',
        summary_bn: '',
        summary_en: '',
        colour: 'green',
        icon: 'info',
        menu: 'TOP',
        position: 0,
        is_visible: true,
        apply_path: '',
        blocks: [],
      },
      {
        id: 'p2',
        slug: 'fees',
        kind: 'PAGE',
        title_bn: 'ফি',
        title_en: 'Fees',
        summary_bn: '',
        summary_en: '',
        colour: 'green',
        icon: 'info',
        menu: 'TOP',
        position: 1,
        is_visible: true,
        apply_path: '',
        blocks: [],
      },
    ],
    site: { logo_id: null, hero_id: null },
    notices: [],
    media: [],
    live_version: 3,
    has_changes: true,
    options: OPTIONS,
    ...over,
  }
}

function serve(data: Overview) {
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/homepage/overview/')) return Promise.resolve(data)
    if (path.startsWith('/homepage/preview/')) {
      return Promise.resolve({ token: 'tok', url: 'http://x/?preview=tok' })
    }
    return Promise.resolve({})
  })
}

beforeEach(async () => {
  mocks.apiFetch.mockReset()
  mocks.codes = ['homepage.manage', 'homepage.publish']
  await i18n.changeLanguage('en')
})

describe('Homepage management page', () => {
  it('lists the pages in the language of the screen (X11, I-64)', async () => {
    await i18n.changeLanguage('bn')
    const data = overview()
    serve(data)
    renderWithProviders(<HomepageManagementPage />)
    expect(await screen.findByText(data.pages[1]!.title_bn)).toBeInTheDocument()
    expect(screen.queryByText(data.pages[1]!.title_en)).toBeNull()
  })

  it('shows what is live and that the draft has unpublished changes', async () => {
    serve(overview())
    renderWithProviders(<HomepageManagementPage />)
    expect(await screen.findByText('Live: version 3')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/not live yet/i)
    expect(screen.getByRole('button', { name: 'Publish' })).toBeEnabled()
  })

  it('has no Publish button for someone who may only edit', async () => {
    mocks.codes = ['homepage.manage']
    serve(overview())
    renderWithProviders(<HomepageManagementPage />)
    await screen.findByText('Live: version 3')
    expect(screen.queryByRole('button', { name: 'Publish' })).not.toBeInTheDocument()
  })

  it('disables Publish while the draft equals the live version', async () => {
    serve(overview({ has_changes: false }))
    renderWithProviders(<HomepageManagementPage />)
    await screen.findByText('Live: version 3')
    expect(screen.getByRole('button', { name: 'Publish' })).toBeDisabled()
  })

  it('publishes with the note and refreshes', async () => {
    const user = userEvent.setup()
    serve(overview())
    renderWithProviders(<HomepageManagementPage />)
    await screen.findByText('Live: version 3')
    await user.type(screen.getByLabelText(/note/i), 'new fee page')
    await user.click(screen.getByRole('button', { name: 'Publish' }))
    await waitFor(() => {
      const call = mocks.apiFetch.mock.calls.find(
        (c) => c[0] === '/homepage/versions/' && c[1]?.method === 'POST',
      )
      expect(call).toBeTruthy()
      expect(JSON.stringify(call?.[1])).toContain('new fee page')
    })
  })
})

describe('the block editor', () => {
  function Harness({ type, start }: { type: 'FEE_TABLE' | 'TEXT'; start: BlockData }) {
    const [data, setData] = useState<BlockData>(start)
    return (
      <>
        <BlockForm type={type} data={data} onChange={setData} options={OPTIONS} media={[]} />
        <pre data-testid="data">{JSON.stringify(data)}</pre>
      </>
    )
  }

  it('chooses a fee by code and offers no place to type an amount', async () => {
    const user = userEvent.setup()
    renderWithProviders(
      <Harness type="FEE_TABLE" start={{ title_bn: '', title_en: '', items: [] }} />,
    )
    expect(screen.getByText(/cannot be typed here/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Add a row' }))
    const select = screen.getByLabelText('Fee code 1')
    await user.selectOptions(select, 'FITNESS')
    const stored = JSON.parse(screen.getByTestId('data').textContent ?? '{}')
    expect(stored.items[0].fee_codes).toEqual(['FITNESS'])
    // no field of the form is for an amount
    expect(screen.queryByLabelText(/amount|price|taka/i)).not.toBeInTheDocument()
    expect(screen.getByTestId('data').textContent).not.toMatch(/amount|price/)
  })

  it('edits both languages of a text block', async () => {
    const user = userEvent.setup()
    renderWithProviders(<Harness type="TEXT" start={{ title_bn: '', title_en: '' }} />)
    const boxes = screen.getAllByRole('textbox')
    await user.type(boxes[0]!, 'শিরোনাম')
    await user.type(boxes[1]!, 'Heading')
    const stored = JSON.parse(screen.getByTestId('data').textContent ?? '{}')
    expect(stored.title_bn).toBe('শিরোনাম')
    expect(stored.title_en).toBe('Heading')
  })
})

describe('reordering', () => {
  it('moves an item with the arrow buttons (keyboard and phone, no drag needed)', async () => {
    const user = userEvent.setup()
    const onMove = vi.fn()
    renderWithProviders(
      <SortableList
        label="Pages"
        items={[{ id: 'a' }, { id: 'b' }, { id: 'c' }]}
        onMove={onMove}
        render={(item) => <span>{item.id}</span>}
      />,
    )
    const items = within(screen.getByRole('list', { name: 'Pages' })).getAllByRole('listitem')
    await user.click(within(items[1]!).getByRole('button', { name: 'Move up' }))
    expect(onMove).toHaveBeenCalledWith(['b', 'a', 'c'])
    await user.click(within(items[1]!).getByRole('button', { name: 'Move down' }))
    expect(onMove).toHaveBeenLastCalledWith(['a', 'c', 'b'])
    // the first item cannot go up
    expect(within(items[0]!).getByRole('button', { name: 'Move up' })).toBeDisabled()
  })
})

describe('the media library', () => {
  it('sends the picture with the alt text in both languages', async () => {
    const user = userEvent.setup()
    const media: HomeMedia[] = []
    serve(overview({ media }))
    renderWithProviders(<HomepageManagementPage />)
    await screen.findByText('Live: version 3')
    await user.click(screen.getByRole('tab', { name: 'Media library' }))
    const file = new File([new Uint8Array([1, 2, 3])], 'logo.png', { type: 'image/png' })
    await user.upload(screen.getByLabelText(/^File$/), file)
    await user.type(screen.getByLabelText('বাংলা'), 'আলট')
    await user.type(screen.getByLabelText('English'), 'Alt text')
    await user.click(screen.getByRole('button', { name: /^Upload/ }))
    await waitFor(() => {
      const call = mocks.apiFetch.mock.calls.find(
        (c) => c[0] === '/homepage/media/' && c[1]?.method === 'POST',
      )
      expect(call).toBeTruthy()
      const body = call?.[1]?.body as FormData
      expect(body.get('alt_en')).toBe('Alt text')
      expect(body.get('alt_bn')).toBe('আলট')
    })
  }, 20_000)
})
