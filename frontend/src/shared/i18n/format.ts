/**
 * Number, money, date and plate formatting. Pure functions; the ONLY place digits, grouping,
 * currency and month names are produced (AGENTS.md §7). Bangla digits when lang is 'bn'.
 */
export type Lang = 'bn' | 'en'

const BN_DIGITS = ['০', '১', '২', '৩', '৪', '৫', '৬', '৭', '৮', '৯'] as const

const BN_MONTHS = [
  'জানুয়ারি',
  'ফেব্রুয়ারি',
  'মার্চ',
  'এপ্রিল',
  'মে',
  'জুন',
  'জুলাই',
  'আগস্ট',
  'সেপ্টেম্বর',
  'অক্টোবর',
  'নভেম্বর',
  'ডিসেম্বর',
] as const

const EN_MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
] as const

const LAKH = 100_000
const CRORE = 10_000_000

/** A typed number with Bangla digits as ASCII digits (for what is sent to the server). */
export function toAsciiDigits(s: string): string {
  return s.replace(/[০-৯]/g, (d) => String(d.charCodeAt(0) - '০'.charCodeAt(0)))
}

export function toBnDigits(s: string | number): string {
  return String(s).replace(/\d/g, (d) => BN_DIGITS[Number(d)] ?? d)
}

/** A zone code in words: ``Z2`` → ``অঞ্চল ২`` / ``Zone 2``. Any other code is shown as it is. */
export function formatZone(code: string | null | undefined, lang: Lang): string {
  const n = /^Z(\d+)$/.exec(code ?? '')?.[1]
  if (!n) return code ?? ''
  return lang === 'bn' ? `অঞ্চল ${toBnDigits(n)}` : `Zone ${n}`
}

/** ``14:30:00`` → ``14:30``, in the digits of the language. */
export function formatClock(time: string | null | undefined, lang: Lang): string {
  return digits((time ?? '').slice(0, 5), lang)
}

function digits(s: string, lang: Lang): string {
  return lang === 'bn' ? toBnDigits(s) : s
}

/** Indian grouping of an integer digit string: 1234567 -> 12,34,567. */
function groupIndian(intPart: string): string {
  if (intPart.length <= 3) return intPart
  const last3 = intPart.slice(-3)
  const rest = intPart.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',')
  return `${rest},${last3}`
}

function toNumber(value: number | string): number {
  return typeof value === 'number' ? value : Number(value)
}

export function formatNumber(
  value: number | string,
  lang: Lang,
  opts: { decimals?: number } = {},
): string {
  const n = toNumber(value)
  if (!Number.isFinite(n)) return ''
  const fixed = Math.abs(n).toFixed(opts.decimals ?? 0)
  const [intPart = '0', frac] = fixed.split('.')
  const body = groupIndian(intPart) + (frac ? `.${frac}` : '')
  const negative = n < 0 && Number(fixed) !== 0
  return digits(`${negative ? '-' : ''}${body}`, lang)
}

function trimZeros(s: string): string {
  return s.includes('.') ? s.replace(/\.?0+$/, '') : s
}

/** ৳ ১২,৫০,০০০ · compact: ৳ ৩.৩৬ কোটি / ৳ 3.36 cr, ৳ ২.৫ লাখ / ৳ 2.5 lakh. */
export function formatMoney(
  amount: number | string,
  lang: Lang,
  opts: { compact?: boolean } = {},
): string {
  const n = toNumber(amount)
  if (!Number.isFinite(n)) return ''
  const sign = n < 0 ? '-' : ''
  const abs = Math.abs(n)
  if (opts.compact && abs >= LAKH) {
    const crore = abs >= CRORE
    const scaled = trimZeros((abs / (crore ? CRORE : LAKH)).toFixed(2))
    const unit = crore ? (lang === 'bn' ? 'কোটি' : 'cr') : lang === 'bn' ? 'লাখ' : 'lakh'
    return `${sign}৳ ${digits(scaled, lang)} ${unit}`
  }
  return `${sign}৳ ${formatNumber(abs, lang, { decimals: Number.isInteger(abs) ? 0 : 2 })}`
}

interface Parts {
  y: number
  m: number
  d: number
  hh?: number
  mm?: number
}

const DATE_ONLY = /^(\d{4})-(\d{2})-(\d{2})$/

/** Date-only strings are used as-is; timestamps are converted to Asia/Dhaka (AGENTS.md §5.8). */
function parts(iso: string | Date): Parts | null {
  if (typeof iso === 'string') {
    const m = DATE_ONLY.exec(iso)
    if (m) return { y: Number(m[1]), m: Number(m[2]), d: Number(m[3]) }
  }
  const date = iso instanceof Date ? iso : new Date(iso)
  if (Number.isNaN(date.getTime())) return null
  const fmt = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Dhaka',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: 'numeric',
    minute: 'numeric',
    hourCycle: 'h23',
  })
  const get = (type: string) =>
    Number(fmt.formatToParts(date).find((p) => p.type === type)?.value ?? 0)
  return { y: get('year'), m: get('month'), d: get('day'), hh: get('hour'), mm: get('minute') }
}

const two = (n: number) => String(n).padStart(2, '0')

/** style 'long': ২০ নভেম্বর ২০২৬ / 20 Nov 2026 · 'numeric': ২০/১১/২০২৬ / 20/11/2026. */
export function formatDate(
  iso: string | Date,
  lang: Lang,
  style: 'long' | 'numeric' = 'long',
): string {
  const p = parts(iso)
  if (!p) return ''
  if (style === 'numeric') return digits(`${two(p.d)}/${two(p.m)}/${p.y}`, lang)
  const month = (lang === 'bn' ? BN_MONTHS : EN_MONTHS)[p.m - 1] ?? ''
  return `${digits(String(p.d), lang)} ${month} ${digits(String(p.y), lang)}`
}

export function formatDateTime(iso: string | Date, lang: Lang): string {
  const p = parts(iso)
  if (!p) return ''
  const time = digits(`${two(p.hh ?? 0)}:${two(p.mm ?? 0)}`, lang)
  return `${formatDate(iso, lang)}, ${time}`
}

export interface PlateParts {
  /** e.g. 'ঢাকা দক্ষিণ-গ' */
  areaBn: string
  /** e.g. 'Dhaka South-GA' */
  areaEn: string
  serial: number
}

/** ঢাকা দক্ষিণ-গ-০০৪২ / Dhaka South-GA-0042 (Schedule III). */
export function formatPlate({ areaBn, areaEn, serial }: PlateParts, lang: Lang): string {
  const area = lang === 'bn' ? areaBn : areaEn
  return `${area}-${digits(String(serial).padStart(4, '0'), lang)}`
}

/** Picks obj[field_bn] / obj[field_en] for the language, falling back to the other when blank. */
export function pickLang(obj: Record<string, unknown>, field: string, lang: Lang): string {
  const bn = obj[`${field}_bn`]
  const en = obj[`${field}_en`]
  const first = lang === 'bn' ? bn : en
  const second = lang === 'bn' ? en : bn
  if (typeof first === 'string' && first.trim() !== '') return first
  return typeof second === 'string' ? second : ''
}
