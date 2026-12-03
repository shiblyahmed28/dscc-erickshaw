import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import { FileUpload } from './FileUpload'

const mocks = vi.hoisted(() => ({ uploadFile: vi.fn() }))
vi.mock('./upload', () => ({ uploadFile: mocks.uploadFile }))

const pdf = (name = 'scan.pdf', size = 1000) =>
  new File([new Uint8Array(size)], name, { type: 'application/pdf' })

beforeEach(() => {
  mocks.uploadFile.mockReset()
})

function pick(file: File) {
  const input = document.querySelector('input[type=file]') as HTMLInputElement
  fireEvent.change(input, { target: { files: [file] } })
}

describe('FileUpload', () => {
  it('shows the allowed types and the size limit', () => {
    renderWithProviders(<FileUpload purpose="PERSON_DOC" />)
    expect(screen.getByText(/PDF, JPG, JPEG, PNG, WEBP/)).toBeInTheDocument()
    expect(document.querySelector('input[type=file]')).toHaveAttribute(
      'accept',
      expect.stringContaining('.pdf'),
    )
  })

  it('rejects a wrong type in the browser without calling the API', () => {
    renderWithProviders(<FileUpload purpose="PERSON_DOC" />)
    pick(new File(['x'], 'virus.exe', { type: 'application/x-msdownload' }))
    expect(screen.getByRole('alert')).toHaveTextContent('এই ধরনের ফাইল গ্রহণযোগ্য নয়')
    expect(mocks.uploadFile).not.toHaveBeenCalled()
  })

  it('rejects an oversize or empty file in the browser', () => {
    renderWithProviders(<FileUpload purpose="PERSON_DOC" />)
    pick(pdf('big.pdf', 6 * 1024 * 1024))
    expect(screen.getByRole('alert')).toHaveTextContent('অনেক বড়')
    pick(new File([], 'empty.pdf', { type: 'application/pdf' }))
    expect(screen.getByRole('alert')).toHaveTextContent('খালি')
    expect(mocks.uploadFile).not.toHaveBeenCalled()
  })

  it('uploads, shows progress, then the file name and the short hash', async () => {
    const uploaded = {
      id: 'f1',
      original_name: 'scan.pdf',
      mime_type: 'application/pdf',
      size_bytes: 1000,
      sha256: 'abcdef0123456789'.repeat(4),
      purpose: 'PERSON_DOC',
    }
    let report: (p: number) => void = () => {}
    let finish: (v: unknown) => void = () => {}
    mocks.uploadFile.mockImplementation(({ onProgress }: { onProgress: (p: number) => void }) => {
      report = onProgress
      return new Promise((resolve) => {
        finish = resolve
      })
    })
    const onUploaded = vi.fn()
    renderWithProviders(<FileUpload purpose="PERSON_DOC" onUploaded={onUploaded} />)
    pick(pdf())

    expect(mocks.uploadFile).toHaveBeenCalledWith(
      expect.objectContaining({ purpose: 'PERSON_DOC' }),
    )
    report(0.5)
    expect(await screen.findByRole('progressbar')).toHaveAttribute('value', '50')
    expect(screen.getByRole('status')).toHaveTextContent('৫০%')

    finish(uploaded)
    expect(await screen.findByText('আপলোড সম্পন্ন')).toBeInTheDocument()
    expect(screen.getByText('scan.pdf')).toBeInTheDocument()
    expect(screen.getByText(/abcdef01/)).toBeInTheDocument()
    expect(onUploaded).toHaveBeenCalledWith(uploaded)

    await userEvent.click(screen.getByRole('button', { name: 'সরিয়ে ফেলুন' }))
    expect(screen.queryByText('আপলোড সম্পন্ন')).toBeNull()
  })

  it("shows the server's message in the current language when the upload fails", async () => {
    mocks.uploadFile.mockRejectedValue(
      new ApiError({
        status: 422,
        type: 'business_rule',
        code: 'FILE_TYPE_NOT_ALLOWED',
        messageBn: 'সার্ভারের বার্তা',
        messageEn: 'Server message',
      }),
    )
    renderWithProviders(<FileUpload purpose="PERSON_DOC" />)
    pick(pdf())
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('সার্ভারের বার্তা'))
  })

  it('never submits the form around it when a failed upload is removed', async () => {
    mocks.uploadFile.mockRejectedValue(new Error('network'))
    const onSubmit = vi.fn((e: { preventDefault: () => void }) => e.preventDefault())
    renderWithProviders(
      <form onSubmit={onSubmit}>
        <FileUpload purpose="PERSON_DOC" />
      </form>,
    )
    pick(pdf())
    await userEvent.click(await screen.findByRole('button', { name: 'সরিয়ে ফেলুন' }))
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('accepts a dropped file', async () => {
    mocks.uploadFile.mockResolvedValue({ id: 'f2', original_name: 'd.pdf', sha256: '0'.repeat(64) })
    const { container } = renderWithProviders(<FileUpload purpose="PERSON_DOC" />)
    const zone = container.querySelector('label') as HTMLElement
    fireEvent.dragOver(zone)
    fireEvent.drop(zone, { dataTransfer: { files: [pdf('d.pdf')] } })
    await waitFor(() => expect(mocks.uploadFile).toHaveBeenCalledOnce())
  })

  it('accepts CSV only for the import purpose', () => {
    const { unmount } = renderWithProviders(<FileUpload purpose="PERSON_DOC" />)
    pick(new File(['a,b'], 'rows.csv', { type: 'text/csv' }))
    expect(screen.getByRole('alert')).toBeInTheDocument()
    unmount()
    mocks.uploadFile.mockResolvedValue({
      id: 'f3',
      original_name: 'rows.csv',
      sha256: '0'.repeat(64),
    })
    renderWithProviders(<FileUpload purpose="IMPORT" />)
    pick(new File(['a,b'], 'rows.csv', { type: 'text/csv' }))
    expect(mocks.uploadFile).toHaveBeenCalledOnce()
  })
})
