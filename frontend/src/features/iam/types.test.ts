import { describe, expect, it } from 'vitest'
import {
  assignmentBody,
  assignmentError,
  EMPTY_ASSIGNMENT,
  permissionDiff,
  roleFits,
} from './types'

const base = { ...EMPTY_ASSIGNMENT, role_id: 'r1' }

describe('assignmentError', () => {
  it('needs a role', () => {
    expect(assignmentError(EMPTY_ASSIGNMENT)).toBe('role')
    expect(assignmentError(base)).toBeNull()
  })

  it('needs ids unless the scope is ALL, and no ids for ALL', () => {
    expect(assignmentError({ ...base, scope_type: 'OFFICE' })).toBe('scopeIds')
    expect(assignmentError({ ...base, scope_type: 'OFFICE', scope_ids: ['o1'] })).toBeNull()
    expect(assignmentError({ ...base, scope_type: 'ALL', scope_ids: ['o1'] })).toBe('scopeIds')
  })

  it('refuses a period that ends before it starts', () => {
    expect(assignmentError({ ...base, valid_from: '2026-12-01', valid_to: '2026-11-01' })).toBe(
      'period',
    )
    expect(
      assignmentError({ ...base, valid_from: '2026-11-01', valid_to: '2026-11-01' }),
    ).toBeNull()
  })
})

describe('assignmentBody', () => {
  it('sends empty dates as null', () => {
    expect(assignmentBody(base)).toEqual({
      role_id: 'r1',
      scope_type: 'ALL',
      scope_ids: [],
      valid_from: null,
      valid_to: null,
    })
  })
})

describe('permissionDiff', () => {
  it('lists added and removed codes, sorted', () => {
    expect(permissionDiff(new Set(['b', 'a', 'c']), new Set(['c', 'd', 'a']))).toEqual({
      added: ['d'],
      removed: ['b'],
    })
    expect(permissionDiff(new Set(['a']), new Set(['a']))).toEqual({ added: [], removed: [] })
  })
})

describe('roleFits', () => {
  it('matches the database rule: a role goes to its own kind; SYSTEM roles to DSCC', () => {
    expect(roleFits('DSCC', 'DSCC')).toBe(true)
    expect(roleFits('POLICE', 'POLICE')).toBe(true)
    expect(roleFits('SYSTEM', 'DSCC')).toBe(true)
    expect(roleFits('SYSTEM', 'POLICE')).toBe(false)
    expect(roleFits('POLICE', 'DSCC')).toBe(false)
    expect(roleFits('DSCC', 'CITIZEN')).toBe(false)
    expect(roleFits('MANUFACTURER', 'POLICE')).toBe(false)
    // X3.4: a committee seat
    for (const org of ['COMMITTEE', 'DSCC', 'POLICE'] as const)
      expect(roleFits('COMMITTEE', org)).toBe(true)
    expect(roleFits('COMMITTEE', 'MANUFACTURER')).toBe(false)
    expect(roleFits('DSCC', 'COMMITTEE')).toBe(false)
  })
})
