import type { TFunction } from 'i18next'
import { formatNumber, type Lang } from '@/shared/i18n/format'

interface Ward {
  number: number
  name_bn?: string | null
  name_en?: string | null
}

/** "Ward 5 · Shahbag", or just "Ward 5" when the ward's name says nothing more. */
export function wardLabel(t: TFunction, lang: Lang, ward: Ward): string {
  const short = t('geo:address.wardShort', { n: formatNumber(ward.number, lang) })
  const name = (lang === 'bn' ? ward.name_bn : ward.name_en)?.trim() ?? ''
  const plain = [short, `Ward ${ward.number}`, `ওয়ার্ড ${formatNumber(ward.number, 'bn')}`]
  return name && !plain.includes(name) ? `${short} · ${name}` : short
}
