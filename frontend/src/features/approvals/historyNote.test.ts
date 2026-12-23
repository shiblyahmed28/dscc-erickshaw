import { describe, expect, it } from 'vitest'
import bnApprovals from '@/locales/bn/approvals.json'
import bnDashboard from '@/locales/bn/dashboard.json'
import enApprovals from '@/locales/en/approvals.json'
import enDashboard from '@/locales/en/dashboard.json'
import bnFinance from '@/locales/bn/finance.json'
import i18n from '@/shared/i18n'
import { historyNote } from './historyNote'

const t = i18n.getFixedT('bn', 'approvals')

describe('notes the system writes into the history', () => {
  it.each([
    'ONLINE',
    'COUNTER',
    'PAY_ORDER',
    'LEGACY',
    'no application fee is due',
    'no fee is due',
    'handover',
    'Issued',
    'form expired',
    'registration fee not paid by the deadline',
    'DL_MAX_ATTEMPTS',
  ])('says "%s" in Bangla', (note) => {
    expect(historyNote(note, t)).toMatch(/[\u0980-\u09FF]/)
  })

  it('keeps the invoice number of a paid note', () => {
    expect(historyNote('paid INV-2026-000007', t)).toContain('INV-2026-000007')
    expect(historyNote('paid INV-2026-000007', t)).not.toContain('paid')
  })

  it('leaves what a person typed as it was', () => {
    for (const typed of ['ছবি অস্পষ্ট', 'Photo is blurred', 'paid in cash']) {
      expect(historyNote(typed, t)).toBe(typed)
    }
  })
})

describe('labels for codes the server sends', () => {
  // the codes of backend/apps/workflow/checks.py
  it.each([
    'AGE',
    'NID_LIMIT',
    'CHASSIS_FREE',
    'CHASSIS_NOT_IN_MASTER',
    'DUPLICATE',
    'NID_MOCK',
    'DOC_QUALITY',
  ])('names the automatic check %s', (code) => {
    expect(bnApprovals.autochecks.code).toHaveProperty(code)
    expect(enApprovals.autochecks.code).toHaveProperty(code)
  })

  it('names every payment method on the dashboard chart', () => {
    for (const method of Object.keys(bnFinance.pay.channel)) {
      expect(bnDashboard.channel).toHaveProperty(method)
      expect(enDashboard.channel).toHaveProperty(method)
    }
  })
})
