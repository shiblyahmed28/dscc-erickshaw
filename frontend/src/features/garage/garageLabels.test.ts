import { describe, expect, it } from 'vitest'
import garageBn from '@/locales/bn/garage.json'
import licencesBn from '@/locales/bn/licences.json'
import licencesEn from '@/locales/en/licences.json'

describe('garage application labels', () => {
  // manual testing: the citizen's form showed `apps.docs.garage_photo_front`
  it('has a paper name in both languages for every garage paper', () => {
    for (const key of Object.keys(garageBn.document))
      for (const [lang, file] of [
        ['bn', licencesBn],
        ['en', licencesEn],
      ] as const)
        expect(file.apps.docs, `${lang} ${key}`).toHaveProperty(key)
  })
})
