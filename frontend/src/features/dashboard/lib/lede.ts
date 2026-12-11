import type { TFunction } from 'i18next'
import { formatNumber } from '@/shared/i18n/format'
import type { Kpis } from '../types'

/** The sentence under the nothi dashboard's title, built from the numbers on the page: how many
 * applications wait in review and how many of those are past their time limit. Handles none, one
 * and many in both languages (the plural forms are in the locale files). */
export function lede(k: Kpis, t: TFunction<'dashboard'>, lang: 'bn' | 'en'): string {
  const review = k.applications.in_review
  const late = k.applications.sla_breached
  if (review === 0) return t('nothi.lede.none')
  const head = t('nothi.lede.review', { count: review, n: formatNumber(review, lang) })
  const tail =
    late > 0
      ? t('nothi.lede.late', { count: late, n: formatNumber(late, lang) })
      : t('nothi.lede.ontime')
  return `${head}; ${tail}`
}
