import { afterEach, describe, expect, it } from 'vitest'
import { actAsHeaders, setActAs } from './actAs'

describe('actAsHeaders', () => {
  afterEach(() => {
    setActAs('manufacturer', null)
    setActAs('citizen', null)
  })

  // the super admin opens the manufacturer's models page: it reads both portal APIs
  it('sends the chosen manufacturer to both manufacturer portal APIs', () => {
    setActAs('manufacturer', { id: 'm-1', label: 'Maker' })
    expect(actAsHeaders('/api/v1/fleet/portal/chassis/')).toEqual({
      'X-Act-As-Manufacturer': 'm-1',
    })
    expect(actAsHeaders('/api/v1/manufacturing/portal/applications/overview/')).toEqual({
      'X-Act-As-Manufacturer': 'm-1',
    })
  })

  it('sends nothing to any other API, and nothing before a choice', () => {
    expect(actAsHeaders('/api/v1/manufacturing/portal/applications/overview/')).toEqual({})
    setActAs('manufacturer', { id: 'm-1', label: 'Maker' })
    expect(actAsHeaders('/api/v1/workflow/applications/')).toEqual({})
    expect(actAsHeaders('/api/v1/citizen/applications/')).toEqual({})
  })
})
