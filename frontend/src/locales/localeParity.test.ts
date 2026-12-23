/// <reference types="node" />
// X18 W28: Bangla and English hold the same keys in every namespace, and no value is empty.
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

const root = __dirname
const files = readdirSync(join(root, 'bn')).filter((f) => f.endsWith('.json'))

function leaves(value: unknown, prefix = ''): Record<string, string> {
  if (typeof value === 'string') return { [prefix]: value }
  if (value && typeof value === 'object') {
    return Object.entries(value).reduce<Record<string, string>>(
      (all, [k, v]) => ({ ...all, ...leaves(v, prefix ? `${prefix}.${k}` : k) }),
      {},
    )
  }
  return { [prefix]: String(value) }
}

const load = (lang: string, file: string) =>
  leaves(JSON.parse(readFileSync(join(root, lang, file), 'utf8')))

// plural and context suffixes may exist in one language only (i18next picks by language rules)
const base = (key: string) => key.replace(/_(zero|one|two|few|many|other)$/, '')

describe('bn and en locale files', () => {
  it('have the same namespaces', () => {
    expect(readdirSync(join(root, 'en')).filter((f) => f.endsWith('.json'))).toEqual(files)
  })
  it.each(files)('%s: the same keys in both languages', (file) => {
    const bn = new Set(Object.keys(load('bn', file)).map(base))
    const en = new Set(Object.keys(load('en', file)).map(base))
    expect([...bn].filter((k) => !en.has(k))).toEqual([])
    expect([...en].filter((k) => !bn.has(k))).toEqual([])
  })
  it.each(files)('%s: no empty text', (file) => {
    for (const lang of ['bn', 'en']) {
      const empty = Object.entries(load(lang, file)).filter(([, v]) => v.trim() === '')
      expect(empty.map(([k]) => `${lang}:${k}`)).toEqual([])
    }
  })
  it('every literal t("key") in the code exists in Bangla and in English', () => {
    const src = join(root, '..')
    const asked: { lang: string; spaces: string[]; key: string; where: string }[] = []
    const walk = (dir: string): void => {
      for (const e of readdirSync(dir, { withFileTypes: true })) {
        const p = join(dir, e.name)
        if (e.isDirectory()) {
          if (e.name !== 'locales') walk(p)
        } else if (/\.(ts|tsx)$/.test(e.name) && !/\.test\./.test(e.name)) {
          const text = readFileSync(p, 'utf8')
          const spaces = [...text.matchAll(/useTranslation\(\s*(\[[^\]]*\]|'[^']*')/g)].flatMap(
            (m) => [...(m[1] ?? '').matchAll(/'([a-zA-Z0-9]+)'/g)].map((x) => x[1] ?? ''),
          )
          for (const m of text.matchAll(/\bt\(\s*'([a-zA-Z][\w.:-]*)'\s*[,)]/g)) {
            const raw = m[1] ?? ''
            const [ns, key] = raw.includes(':') ? (raw.split(':') as [string, string]) : ['', raw]
            asked.push({
              lang: '',
              spaces: ns ? [ns] : spaces,
              key,
              where: p.replace(src, 'src'),
            })
          }
        }
      }
    }
    walk(src)
    const cache = new Map<string, Set<string>>()
    const keysOf = (lang: string, ns: string): Set<string> => {
      const id = `${lang}/${ns}`
      if (!cache.has(id)) {
        try {
          cache.set(id, new Set(Object.keys(load(lang, `${ns}.json`)).map(base)))
        } catch {
          cache.set(id, new Set())
        }
      }
      return cache.get(id) ?? new Set()
    }
    const missing = new Set<string>()
    for (const q of asked) {
      if (!q.spaces.length) continue // a helper that takes the namespace elsewhere
      for (const lang of ['bn', 'en'])
        if (!q.spaces.some((ns) => keysOf(lang, ns).has(base(q.key))))
          missing.add(`${lang} ${q.spaces.join('|')}:${q.key} (${q.where})`)
    }
    expect(asked.length).toBeGreaterThan(500)
    expect([...missing]).toEqual([])
  })
})
