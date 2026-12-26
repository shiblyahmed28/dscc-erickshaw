import { describe, expect, it } from 'vitest'
import { rowProblemText } from './rowProblems'

describe('rowProblemText', () => {
  const row = { row: 2, problems: ['motor_no: required'], problems_bn: ['মোটর নম্বর: দিতে হবে'] }
  it('follows the language of the page', () => {
    expect(rowProblemText(row, 'bn')).toBe('মোটর নম্বর: দিতে হবে')
    expect(rowProblemText(row, 'en')).toBe('motor_no: required')
  })
  it('falls back to the English notes', () => {
    expect(rowProblemText({ row: 3, problems: ['a', 'b'] }, 'bn')).toBe('a; b')
  })
})
