import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import bn from '@/locales/bn/applications.json'
import { renderWithProviders } from '@/test/utils'
import type { ApplicationDocument } from '../types'
import { DocumentList } from './DocumentList'

it('names the applicant’s signature, which is stored as an OTHER document (B-052)', () => {
  const doc = {
    id: 'd1',
    doc_type: 'OTHER',
    subtype: 'SIGNATURE',
    file_id: null,
    original_name: 'sign.png',
    status: 'PENDING',
  } as unknown as ApplicationDocument
  renderWithProviders(<DocumentList documents={[doc]} />)
  expect(screen.getByText(new RegExp(bn.docType.SIGNATURE))).toBeInTheDocument()
  expect(screen.queryByText(new RegExp(bn.docType.OTHER))).toBeNull()
})
