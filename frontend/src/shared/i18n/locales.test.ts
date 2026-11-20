import { describe, expect, it } from 'vitest'
import { resources } from './resources'
import { NAMESPACES } from '.'

function keys(obj: unknown, prefix = ''): string[] {
  if (obj === null || typeof obj !== 'object') return [prefix]
  return Object.entries(obj as Record<string, unknown>).flatMap(([k, v]) =>
    keys(v, prefix ? `${prefix}.${k}` : k),
  )
}

describe('locales', () => {
  it.each(NAMESPACES)('namespace %s has identical keys in bn and en', (ns) => {
    const bn = keys(resources.bn[ns]).sort()
    const en = keys(resources.en[ns]).sort()
    expect(bn.length).toBeGreaterThan(0)
    expect(bn).toEqual(en)
  })

  it('has no empty strings', () => {
    for (const lang of ['bn', 'en'] as const) {
      for (const ns of NAMESPACES) {
        const walk = (o: unknown, path: string) => {
          if (typeof o === 'string') expect(o.trim(), `${lang}:${ns}:${path}`).not.toBe('')
          else if (o && typeof o === 'object')
            Object.entries(o).forEach(([k, v]) => walk(v, `${path}.${k}`))
        }
        walk(resources[lang][ns], '')
      }
    }
  })
})
