import { describe, expect, it } from 'vitest'
import bn from '@/locales/bn/applications.json'
import en from '@/locales/en/applications.json'

describe('application flags', () => {
  // a service request with an undecided fee showed the raw key to the officer
  it.each([bn, en])('has words for the undecided fee flag', (labels) => {
    expect(labels.flag.FEE_PENDING_DSCC).toBeTruthy()
  })
})
