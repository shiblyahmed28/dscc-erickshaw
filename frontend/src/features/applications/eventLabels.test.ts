import { describe, expect, it } from 'vitest'
import bn from '@/locales/bn/applications.json'
import en from '@/locales/en/applications.json'

// every event the engine writes shows a label in the officer timeline (W5 audit)
const EVENTS = [
  'CREATED', 'FORM_BOUGHT', 'SUBMITTED', 'STEP_SKIPPED', 'STEP_APPROVED', 'RETURNED',
  'CLARIFICATION_REQUESTED', 'CLARIFIED', 'ESCALATED', 'APPROVED', 'REJECTED', 'ISSUED',
  'APPEALED', 'APPEAL_DECIDED', 'WITHDRAWN', 'COMMENT',
] // prettier-ignore

describe('timeline event labels', () => {
  it('exist in Bangla and English', () => {
    for (const locale of [en, bn]) {
      for (const code of EVENTS)
        expect(locale.event[code as keyof typeof locale.event]).toBeTruthy()
    }
  })
})
