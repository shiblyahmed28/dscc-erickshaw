import { QueryClient } from '@tanstack/react-query'
import { expect, it } from 'vitest'
import { refreshAfterPayment } from './refresh'

it('makes the application, its tasks and the case fresh after a payment (X11, I-51)', () => {
  const qc = new QueryClient()
  const moved = [
    ['finance', 'invoices', 'a1'],
    ['applications', 'detail', 'a1'],
    ['approvals', 'counts'],
    ['licence-apps', 'detail', 'a1'],
    ['fleet', 'profile', 'v1'],
    ['enforcement', 'case', 'c1'],
  ]
  for (const key of [...moved, ['geo', 'zones']]) qc.setQueryData(key, {})
  refreshAfterPayment(qc)
  for (const key of moved) expect(qc.getQueryState(key)?.isInvalidated, key.join('/')).toBe(true)
  expect(qc.getQueryState(['geo', 'zones'])?.isInvalidated).toBe(false)
})
