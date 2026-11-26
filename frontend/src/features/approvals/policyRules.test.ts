import { describe, expect, it } from 'vitest'
import { needsNoRole } from './policyRules'
import type { PolicyStep } from './types'

const step = (extra: Record<string, unknown>) => ({ step_no: 1, role: '', ...extra }) as PolicyStep

describe('policy steps and roles', () => {
  it('asks a role only of officer tasks', () => {
    expect(needsNoRole(step({}))).toBe(false) // an old officer step
    expect(needsNoRole(step({ stage_kind: 'TASK', organisation_kind: 'DSCC' }))).toBe(false)
    expect(needsNoRole(step({ stage_kind: 'PAYMENT', organisation_kind: 'CITIZEN' }))).toBe(true)
    expect(needsNoRole(step({ stage_kind: 'BOOKING', organisation_kind: 'POLICE' }))).toBe(true)
    expect(needsNoRole(step({ stage_kind: 'SYSTEM', organisation_kind: 'SYSTEM' }))).toBe(true)
    expect(needsNoRole(step({ stage_kind: 'TASK', organisation_kind: 'CITIZEN' }))).toBe(true)
  })
})
