import { useTranslation } from 'react-i18next'
import type { Lang } from './format'

/** Current UI language ('bn' | 'en'). */
export function useLang(): Lang {
  const { i18n } = useTranslation()
  return i18n.language === 'en' ? 'en' : 'bn'
}
