import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { DocumentGallery } from './DocumentGallery'
import { DocumentViewer, type ViewerItem } from './DocumentViewer'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))

const FILES: Record<string, { mime_type: string; name: string }> = {
  img: { mime_type: 'image/png', name: 'photo.png' },
  pdf: { mime_type: 'application/pdf', name: 'form.pdf' },
  zip: { mime_type: 'application/zip', name: 'x.zip' },
}
const ITEMS: ViewerItem[] = [
  { fileId: 'img', label: 'ছবি' },
  { fileId: 'pdf', label: 'ফরম' },
  { fileId: 'zip', label: 'অন্যান্য' },
]

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((url: string) => {
    const id = /files\/([^/]+)\/url\/\?inline=1/.exec(url)?.[1] ?? ''
    const f = FILES[id]
    return f
      ? Promise.resolve({ ...f, url: `https://files.test/${id}`, expires_at: 'x' })
      : Promise.reject(new Error('missing'))
  })
})

function Harness({ start = 0 }: { start?: number }) {
  const [i, setI] = useState<number | null>(start)
  return <DocumentViewer items={ITEMS} index={i} onIndex={setI} />
}

describe('DocumentViewer', () => {
  it('asks for the inline link and shows an image with zoom and rotate', async () => {
    renderWithProviders(<Harness />)
    const img = await screen.findByRole('img', { name: 'ছবি' })
    expect(img).toHaveAttribute('src', 'https://files.test/img')
    expect(mocks.apiFetch).toHaveBeenCalledWith('/core/files/img/url/?inline=1')
    await userEvent.click(screen.getByRole('button', { name: 'বড় করুন' }))
    expect(img.style.transform).toContain('scale(1.25)')
    await userEvent.click(screen.getByRole('button', { name: 'ঘোরান' }))
    expect(img.style.transform).toContain('rotate(90deg)')
  })

  it('moves with next/previous and the arrow keys, and shows a PDF inline', async () => {
    renderWithProviders(<Harness />)
    await screen.findByRole('img', { name: 'ছবি' })
    await userEvent.click(screen.getByRole('button', { name: 'পরের ফাইল' }))
    const frame = await screen.findByTitle('ফরম')
    expect(frame).toHaveAttribute('src', 'https://files.test/pdf')
    await userEvent.keyboard('{ArrowLeft}')
    expect(await screen.findByRole('img', { name: 'ছবি' })).toBeInTheDocument()
  })

  it('says so for a file type it cannot show, and when the link fails', async () => {
    renderWithProviders(<Harness start={2} />)
    expect(await screen.findByText(/নতুন ট্যাবে খুলুন/, { selector: 'p' })).toBeInTheDocument()
  })

  it('reports a file that cannot be opened (no permission, expired)', async () => {
    mocks.apiFetch.mockImplementation(() => Promise.reject(new Error('404')))
    renderWithProviders(<Harness />)
    expect(await screen.findByRole('alert')).toHaveTextContent('ফাইলটি খোলা যায়নি')
  })
})

describe('DocumentGallery', () => {
  it('shows thumbnails and opens the viewer on the clicked one', async () => {
    renderWithProviders(<DocumentGallery items={ITEMS} />)
    await userEvent.click(await screen.findByRole('button', { name: /দেখুন: ফরম/ }))
    await waitFor(() => expect(screen.getByTitle('ফরম')).toBeInTheDocument())
  })

  it('shows the empty text when there is nothing', () => {
    renderWithProviders(<DocumentGallery items={[]} empty="কিছু নেই" />)
    expect(screen.getByText('কিছু নেই')).toBeInTheDocument()
  })
})
