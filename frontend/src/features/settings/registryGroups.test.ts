import { describe, expect, it } from 'vitest'
import bn from '@/locales/bn/settings.json'
import en from '@/locales/en/settings.json'

/** The groups of the settings registry (the backend sweep test holds the same list). */
const GROUPS = [
  'appearance',
  'assignment',
  'card',
  'chassis',
  'citizen',
  'city',
  'countersign',
  'driving',
  'enforcement',
  'fitness',
  'fleet',
  'garage',
  'licence',
  'mushak',
  'nid_limits',
  'number_format',
  'plate',
  'refund',
  'registration',
  'signatory',
  'system',
  'tags',
]

describe('settings groups', () => {
  it('every group has a name in both languages (B-154)', () => {
    expect(GROUPS.filter((g) => !(g in bn.registry.group))).toEqual([])
    expect(GROUPS.filter((g) => !(g in en.registry.group))).toEqual([])
  })
})
