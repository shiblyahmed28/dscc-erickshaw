import { toBnDigits } from './format'

/** The revised Bangladesh calendar (1987): Boishakh to Bhadro have 31 days, Ashwin to Chaitra 30,
 * Falgun 31 in a leap year. A month starts on a fixed Gregorian day, so the leap day needs no rule
 * of its own: 29 February simply falls inside Falgun. The year is the Gregorian year minus 593 from
 * 14 April, minus 594 before it. (X12.3: the top bar of the nothi style and the poth crumb.) */
const MONTHS = {
  bn: [
    'বৈশাখ',
    'জ্যৈষ্ঠ',
    'আষাঢ়',
    'শ্রাবণ',
    'ভাদ্র',
    'আশ্বিন',
    'কার্তিক',
    'অগ্রহায়ণ',
    'পৌষ',
    'মাঘ',
    'ফাল্গুন',
    'চৈত্র',
  ],
  en: [
    'Boishakh',
    'Joishtho',
    'Asharh',
    'Srabon',
    'Bhadro',
    'Ashwin',
    'Kartik',
    'Agrahayan',
    'Poush',
    'Magh',
    'Falgun',
    'Chaitra',
  ],
} as const // fmt: skip

/** Gregorian [month, day] on which Bangla month 0 (Boishakh) … 11 (Chaitra) begins. */
const STARTS: readonly (readonly [number, number])[] = [
  [4, 14],
  [5, 15],
  [6, 15],
  [7, 16],
  [8, 16],
  [9, 16],
  [10, 16],
  [11, 15],
  [12, 15],
  [1, 14],
  [2, 13],
  [3, 15],
] // fmt: skip

export interface BanglaDate {
  year: number
  /** 0 = Boishakh … 11 = Chaitra */
  month: number
  day: number
}

/** The calendar date of a moment in Asia/Dhaka, as year, month (1-12) and day. */
function dhakaParts(date: Date | string): [number, number, number] {
  if (typeof date === 'string' && /^\d{4}-\d{2}-\d{2}/.test(date)) {
    return [Number(date.slice(0, 4)), Number(date.slice(5, 7)), Number(date.slice(8, 10))]
  }
  const iso = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Dhaka',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(typeof date === 'string' ? new Date(date) : date)
  return [Number(iso.slice(0, 4)), Number(iso.slice(5, 7)), Number(iso.slice(8, 10))]
}

const key = (month: number, day: number) => month * 100 + day

export function banglaDate(date: Date | string): BanglaDate {
  const [y, m, d] = dhakaParts(date)
  // the last month that has started on or before this day of the calendar year; before 14
  // January it is still Poush, which began on 15 December of the year before
  let month = 8
  let startYear = y - 1
  let start: readonly [number, number] = STARTS[8] as readonly [number, number]
  const order = [...STARTS.keys()].sort(
    (a, b) => key(...(STARTS[a] as [number, number])) - key(...(STARTS[b] as [number, number])),
  )
  for (const i of order) {
    const s = STARTS[i] as readonly [number, number]
    if (key(s[0], s[1]) <= key(m, d)) {
      month = i
      start = s
      startYear = y
    }
  }
  const day = Math.round(
    (Date.UTC(y, m - 1, d) - Date.UTC(startYear, start[0] - 1, start[1])) / 86_400_000,
  )
  return { year: key(m, d) >= key(4, 14) ? y - 593 : y - 594, month, day: day + 1 }
}

/** "২৬ অগ্রহায়ণ ১৪৩৩" or "26 Agrahayan 1433". */
export function formatBanglaCalendar(date: Date | string, lang: 'bn' | 'en'): string {
  const b = banglaDate(date)
  const month = MONTHS[lang][b.month]
  return lang === 'bn'
    ? `${toBnDigits(b.day)} ${month} ${toBnDigits(b.year)}`
    : `${b.day} ${month} ${b.year}`
}
