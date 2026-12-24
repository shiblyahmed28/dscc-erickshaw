import { describe, expect, it } from 'vitest'
import { acceptFor, checkFile, maxKbFor, shortHash } from './validation'

const file = (name: string, size = 1000, type = '') => ({ name, size, type })

describe('checkFile', () => {
  it('accepts PDF, JPEG, PNG and WebP by extension and type', () => {
    for (const [name, type] of [
      ['a.pdf', 'application/pdf'],
      ['a.jpg', 'image/jpeg'],
      ['a.JPEG', 'image/jpeg'],
      ['a.png', 'image/png'],
      ['a.webp', 'image/webp'],
    ] as const) {
      expect(checkFile(file(name, 1000, type), 'PERSON_DOC')).toBeNull()
    }
  })

  it('accepts a file whose browser type is empty if the extension is allowed', () => {
    expect(checkFile(file('scan.pdf'), 'PERSON_DOC')).toBeNull()
  })

  it('rejects empty files and files over the limit', () => {
    expect(checkFile(file('a.pdf', 0), 'PERSON_DOC')).toBe('empty')
    expect(checkFile(file('a.pdf', 6 * 1024 * 1024), 'PERSON_DOC', 5)).toBe('tooLarge')
    expect(checkFile(file('a.pdf', 5 * 1024 * 1024), 'PERSON_DOC', 5)).toBeNull() // exactly at the limit
  })

  it('rejects other types, spoofed extensions and missing extensions', () => {
    expect(checkFile(file('virus.exe', 100, 'application/x-msdownload'), 'PERSON_DOC')).toBe('type')
    expect(checkFile(file('virus.pdf', 100, 'application/x-msdownload'), 'PERSON_DOC')).toBe('type')
    expect(checkFile(file('noextension', 100, 'application/pdf'), 'PERSON_DOC')).toBe('type')
    expect(checkFile(file('a.gif', 100, 'image/gif'), 'PERSON_DOC')).toBe('type')
  })

  it('allows CSV and XLSX only for the IMPORT purpose', () => {
    expect(checkFile(file('rows.csv', 100, 'text/csv'), 'IMPORT')).toBeNull()
    expect(checkFile(file('rows.xlsx'), 'IMPORT')).toBeNull()
    expect(checkFile(file('rows.csv', 100, 'text/csv'), 'PERSON_DOC')).toBe('type')
    expect(checkFile(file('rows.xlsx'), 'EVIDENCE')).toBe('type')
  })
})

describe('helpers', () => {
  it('holds a staff signature and photo to the limits the server applies', () => {
    expect(acceptFor('STAFF_SIGNATURE')).toBe('.png')
    expect(acceptFor('STAFF_PHOTO')).toBe('.jpg,.jpeg,.png')
    expect(checkFile(file('s.jpg', 100, 'image/jpeg'), 'STAFF_SIGNATURE')).toBe('type')
    expect(checkFile(file('s.png', 501 * 1024, 'image/png'), 'STAFF_SIGNATURE')).toBe('tooLarge')
    expect(checkFile(file('s.png', 500 * 1024, 'image/png'), 'STAFF_SIGNATURE')).toBeNull()
    expect(maxKbFor('PERSON_DOC')).toBe(5 * 1024)
  })

  it('builds the accept attribute per purpose', () => {
    expect(acceptFor('PERSON_DOC').split(',').sort()).toEqual([
      '.jpeg',
      '.jpg',
      '.pdf',
      '.png',
      '.webp',
    ])
    expect(acceptFor('IMPORT')).toContain('.csv')
    expect(acceptFor('IMPORT')).toContain('.xlsx')
  })

  it('shortens a SHA-256 to 8 characters', () => {
    expect(shortHash('0123456789abcdef'.repeat(4))).toBe('01234567')
  })
})
