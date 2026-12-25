import { QueryClient } from '@tanstack/react-query'
import { expect, it } from 'vitest'
import { refreshLicenceWork } from './refresh'

it('makes the application, its visit, checklists and committee rounds fresh (X11, I-57)', async () => {
  const qc = new QueryClient()
  const moved = [
    ['licence-apps', 'review', 'a1'],
    ['approvals', 'counts'],
    ['committees', 'round', 'r1'],
    ['checklists', 'runs', 'a1'],
    ['appointments', 'application=a1'],
    ['licensing-options', 'a1'],
    ['driving', 'verification', 'a1'],
    ['garage', 'verification', 'a1'],
  ]
  for (const key of [...moved, ['geo', 'zones']]) qc.setQueryData(key, {})
  await refreshLicenceWork(qc)
  for (const key of moved) expect(qc.getQueryState(key)?.isInvalidated, key.join('/')).toBe(true)
  expect(qc.getQueryState(['geo', 'zones'])?.isInvalidated).toBe(false)
})
