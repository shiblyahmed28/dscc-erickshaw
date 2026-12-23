import { describe, expect, it } from 'vitest'
import routes from './routes.tsx?raw'

describe('officer page titles', () => {
  // X18-T9 (B-029): the application page was titled with its "Back to the list" link
  it('never uses a back-link label as a page title', () => {
    expect(routes.match(/'[a-z]+:[A-Za-z.]*\.back'/g)).toBeNull()
  })
})
