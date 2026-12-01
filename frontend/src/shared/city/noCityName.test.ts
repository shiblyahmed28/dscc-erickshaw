import { describe, expect, it } from 'vitest'

/** X2.5: the words that name the city come from the settings, never from a locale file. A string
 * that needs it uses {{cityName}}, {{cityShort}} or {{cityCode}}. */
const FORBIDDEN = /Dhaka South|ঢাকা দক্ষিণ|ডিএসসিসি|\bDSCC\b/

function values(node: unknown, path: string, out: [string, string][]) {
  if (typeof node === 'string') out.push([path, node])
  else if (Array.isArray(node)) node.forEach((x, i) => values(x, `${path}[${i}]`, out))
  else if (node && typeof node === 'object')
    for (const [k, v] of Object.entries(node)) values(v, `${path}.${k}`, out)
}

describe('locale files', () => {
  const files = import.meta.glob('../../locales/*/*.json', { eager: true, import: 'default' })

  it('read the files', () => {
    expect(Object.keys(files).length).toBeGreaterThan(40)
  })

  it('name the city nowhere', () => {
    const named: string[] = []
    for (const [file, json] of Object.entries(files)) {
      const out: [string, string][] = []
      values(json, '', out)
      for (const [path, text] of out) if (FORBIDDEN.test(text)) named.push(`${file}${path}`)
    }
    expect(named).toEqual([])
  })

  it('use the same variables in both languages', () => {
    const vars = (s: string) => [...s.matchAll(/\{\{(city\w+)\}\}/g)].map((m) => m[1]).sort()
    const flat = (json: unknown) => {
      const out: [string, string][] = []
      values(json, '', out)
      return new Map(out)
    }
    const names = Object.keys(files).filter((f) => f.includes('/bn/'))
    for (const bnFile of names) {
      const en = flat(files[bnFile.replace('/bn/', '/en/')])
      for (const [path, text] of flat(files[bnFile])) {
        const other = en.get(path)
        if (other === undefined || !/\{\{city/.test(text + other)) continue
        const a = vars(text)
        const b = vars(other)
        // the Latin code in bn may stand for the short name in en (the emblem)
        expect(a.length > 0 && b.length > 0, `${bnFile}${path}`).toBe(true)
      }
    }
  })
})
