import { describe, expect, it } from 'vitest'
import bn from '@/locales/bn/person.json'
import en from '@/locales/en/person.json'

// Schedule I item 9 (W5.3): the list the form offers and the API accepts
const EDUCATION = [
  'NONE',
  'PSC',
  'JSC',
  'SSC',
  'HSC',
  'DIPLOMA',
  'HONOURS',
  'MASTERS',
  'PHD',
  'OTHER',
]

describe('education list', () => {
  it('has a Bangla and an English label for every value and no old ones', () => {
    for (const locale of [en, bn]) {
      expect(Object.keys(locale.education).sort()).toEqual([...EDUCATION].sort())
      expect(locale.form.educationOther).toBeTruthy()
    }
  })
})
