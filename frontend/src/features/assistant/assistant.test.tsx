import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import i18n from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import { ChatWidget } from './components/ChatWidget'
import { isSitePage, safePath } from './lib/safePath'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const reply = (over: Record<string, unknown> = {}) => ({
  text: 'আপনার একটি কাজ বাকি।',
  quick_replies: ['আমার কত বকেয়া আছে?'],
  links: [{ label: 'ফি পরিশোধ করুন', path: '/dues/abc/pay' }],
  intent: 'task:citizen.next_steps',
  confidence: 100,
  lang: 'bn',
  ...over,
})

beforeEach(() => mocks.apiFetch.mockReset())

async function openIt(portal: 'citizen' | 'officer' = 'citizen') {
  const user = userEvent.setup()
  renderWithProviders(<ChatWidget portal={portal} />)
  await user.click(screen.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' }))
  return user
}

describe('ChatWidget', () => {
  it('is a button first; the window opens with a welcome and three starter questions', async () => {
    renderWithProviders(<ChatWidget portal="citizen" />)
    expect(screen.queryByRole('dialog')).toBeNull()
    const user = userEvent.setup()
    const button = screen.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' })
    expect(button).toHaveAttribute('aria-expanded', 'false')
    await user.click(button)

    const dialog = screen.getByRole('dialog', { name: 'সহায়তা সহকারী' })
    expect(within(dialog).getByText(/আসসালামু আলাইকুম/)).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'আমার পরবর্তী করণীয় কী?' })).toBeVisible()
    expect(within(dialog).getAllByRole('button', { name: /\?$/ })).toHaveLength(3)
    expect(screen.getByLabelText('আপনার প্রশ্ন')).toHaveFocus()
  })

  it('asks the officer endpoint from the officer portal and says it is the officer assistant', async () => {
    mocks.apiFetch.mockResolvedValue(reply({ links: [], quick_replies: [] }))
    const user = await openIt('officer')
    const dialog = screen.getByRole('dialog', { name: 'সহায়তা সহকারী' })
    expect(within(dialog).getByText('কর্মকর্তা সহকারী')).toBeVisible()
    expect(within(dialog).getByText(/কিংবা মোবাইল/)).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'আজকের সংখ্যা' }))
    expect(mocks.apiFetch.mock.calls[0]?.[0]).toBe('/assistant/officer/message/')
  })

  it('shows the officer starters in the officer portal', async () => {
    await openIt('officer')
    expect(screen.getByRole('button', { name: 'আজকের সংখ্যা' })).toBeVisible()
    // a suggested lookup, as the X14 prompt asks (§3.4)
    expect(screen.getByRole('button', { name: 'গ-০১-১২৩৪ কার?' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'আমার কত বকেয়া আছে?' })).toBeNull()
  })

  it('sends the question with the language on the screen and shows the answer, a link button and a chip', async () => {
    mocks.apiFetch.mockResolvedValue(reply())
    const user = await openIt()
    await user.type(screen.getByLabelText('আপনার প্রশ্ন'), 'আমার পরবর্তী করণীয় কী?')
    await user.click(screen.getByRole('button', { name: 'পাঠান' }))

    expect(await screen.findByText('আপনার একটি কাজ বাকি।')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/assistant/citizen/message/', {
      method: 'POST',
      body: { message: 'আমার পরবর্তী করণীয় কী?', lang: 'bn' },
    })
    expect(screen.getByRole('link', { name: 'ফি পরিশোধ করুন' })).toHaveAttribute(
      'href',
      '/dues/abc/pay',
    )
    expect(screen.getByRole('button', { name: 'আমার কত বকেয়া আছে?' })).toBeVisible()
    expect(screen.getByLabelText('আপনার প্রশ্ন')).toHaveValue('')
  })

  it('sends English when the screen is in English', async () => {
    await i18n.changeLanguage('en')
    mocks.apiFetch.mockResolvedValue(
      reply({ text: 'Nothing is waiting.', links: [], quick_replies: [] }),
    )
    const user = userEvent.setup()
    renderWithProviders(<ChatWidget portal="citizen" />)
    await user.click(screen.getByRole('button', { name: 'Open the help assistant' }))
    await user.click(screen.getByRole('button', { name: 'What should I do next?' }))
    expect(await screen.findByText('Nothing is waiting.')).toBeInTheDocument()
    expect(mocks.apiFetch.mock.calls[0]?.[1]).toMatchObject({
      body: { message: 'What should I do next?', lang: 'en' },
    })
  })

  it('shows a typing indicator while the answer is awaited, and keeps Send off', async () => {
    let finish: (v: unknown) => void = () => undefined
    mocks.apiFetch.mockReturnValue(new Promise((resolve) => (finish = resolve)))
    const user = await openIt()
    await user.click(screen.getByRole('button', { name: 'আমার পরবর্তী করণীয় কী?' }))
    expect(await screen.findByRole('status')).toHaveTextContent('সহকারী লিখছে')
    expect(screen.getByRole('button', { name: 'পাঠান' })).toBeDisabled()
    finish(reply({ links: [], quick_replies: [] }))
    await waitFor(() => expect(screen.queryByRole('status')).toBeNull())
  })

  it('does not send an empty or blank question', async () => {
    const user = await openIt()
    expect(screen.getByRole('button', { name: 'পাঠান' })).toBeDisabled()
    await user.type(screen.getByLabelText('আপনার প্রশ্ন'), '   ')
    expect(screen.getByRole('button', { name: 'পাঠান' })).toBeDisabled()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('tells the user to wait on a 429 and apologises on any other failure', async () => {
    mocks.apiFetch.mockRejectedValueOnce(
      new ApiError({
        status: 429,
        type: 'throttled',
        code: 'THROTTLED',
        messageBn: '',
        messageEn: '',
      }),
    )
    const user = await openIt()
    await user.click(screen.getByRole('button', { name: 'আমার পরবর্তী করণীয় কী?' }))
    expect(await screen.findByText(/খুব দ্রুত প্রশ্ন করছেন/)).toBeInTheDocument()

    mocks.apiFetch.mockRejectedValueOnce(new Error('boom'))
    await user.type(screen.getByLabelText('আপনার প্রশ্ন'), 'ফি কত')
    await user.click(screen.getByRole('button', { name: 'পাঠান' }))
    expect(await screen.findByText(/উত্তর দিতে পারলাম না/)).toBeInTheDocument()
  })

  it('closes with Escape and gives the focus back to the button', async () => {
    const user = await openIt()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' })).toHaveFocus()
  })

  it('drops a link that leaves the portal', async () => {
    mocks.apiFetch.mockResolvedValue(
      reply({
        links: [
          { label: 'ভেতরে', path: '/vehicles/1' },
          { label: 'বাইরে', path: 'https://evil.example/x' },
          { label: 'প্রোটোকল', path: '//evil.example/x' },
        ],
      }),
    )
    const user = await openIt()
    await user.click(screen.getByRole('button', { name: 'আমার পরবর্তী করণীয় কী?' }))
    expect(await screen.findByRole('link', { name: 'ভেতরে' })).toBeVisible()
    expect(screen.queryByRole('link', { name: 'বাইরে' })).toBeNull()
    expect(screen.queryByRole('link', { name: 'প্রোটোকল' })).toBeNull()
  })

  it('opens a page of the public homepage (the contact link) as a plain link, not a portal route', async () => {
    mocks.apiFetch.mockResolvedValue(
      reply({ links: [{ label: 'যোগাযোগ', path: '/pages/contact.html' }] }),
    )
    const user = await openIt()
    await user.click(screen.getByRole('button', { name: 'আমার পরবর্তী করণীয় কী?' }))
    expect(await screen.findByRole('link', { name: 'যোগাযোগ' })).toHaveAttribute(
      'href',
      '/pages/contact.html',
    )
  })

  it('limits the field to the 300 characters the API takes', async () => {
    await openIt()
    expect(screen.getByLabelText('আপনার প্রশ্ন')).toHaveAttribute('maxlength', '300')
  })
})

describe('site pages', () => {
  it('knows a page of the public homepage', () => {
    expect(isSitePage('/pages/contact.html')).toBe(true)
    expect(isSitePage('/home')).toBe(false)
  })
})

describe('safePath', () => {
  it('keeps a path inside the portal only', () => {
    expect(safePath('/dues')).toBe('/dues')
    expect(safePath('https://x.y/z')).toBeNull()
    expect(safePath('//x.y/z')).toBeNull()
    expect(safePath('javascript:alert(1)')).toBeNull()
  })
})
