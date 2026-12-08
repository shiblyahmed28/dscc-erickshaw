import { renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { useDemoDates } from './useDemoDates'

const me = vi.hoisted(() => ({ data: undefined as unknown }))
vi.mock('./useMe', () => ({ useMe: () => me }))

describe('useDemoDates', () => {
  it('is off unless the server says the demonstration aid is on', () => {
    expect(renderHook(() => useDemoDates()).result.current).toBe(false)
    me.data = { demo_any_inspection_date: true }
    expect(renderHook(() => useDemoDates()).result.current).toBe(true)
  })
})
