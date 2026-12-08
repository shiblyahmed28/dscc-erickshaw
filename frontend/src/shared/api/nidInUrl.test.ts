import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiFetch, nidInUrl } from './client'
import { ApiError } from './errors'

afterEach(() => vi.unstubAllGlobals())

describe('a NID never goes in a URL (rule 2, X10.3 audit)', () => {
  it('refuses a NID in a search box before anything is sent', async () => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    for (const nid of ['1234567890', '1234567890123', '12345678901234567', '১২৩৪৫৬৭৮৯০']) {
      const err = await apiFetch(`/person/owners/?q=${encodeURIComponent(nid)}`).catch((e) => e)
      expect(err).toBeInstanceOf(ApiError)
      expect((err as ApiError).code).toBe('SEARCH_NID_USE_POST')
      expect((err as ApiError).message).not.toContain(nid)
    }
    expect(fetch).not.toHaveBeenCalled()
  })

  it('checks every search parameter and a parameter named nid', () => {
    expect(nidInUrl('/fleet/vehicles/?page=1&search=123-456-7890')).toBe(true)
    expect(nidInUrl('/x/?nid=abc')).toBe(true)
  })

  it('lets names, short numbers, mobiles and plates through', () => {
    for (const q of ['করিম', '1234', '01712345678', '+8801712345678', 'DSCC-ER-2026']) {
      expect(nidInUrl(`/person/owners/?q=${encodeURIComponent(q)}`)).toBe(false)
    }
    expect(nidInUrl('/person/owners/')).toBe(false)
  })

  it('leaves the citizen accounts to their own check', () => {
    expect(nidInUrl('/iam/citizen-accounts/?q=8801712345678')).toBe(false)
  })
})
