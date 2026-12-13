import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import type { Lang } from './format'
import { resources } from './resources'
import { cityVariables, DEFAULT_CITY, followLanguage } from '@/shared/city/city'

export const LANG_STORAGE_KEY = 'dscc.lang'
export const LANGS: readonly Lang[] = ['bn', 'en']
export const DEFAULT_LANG: Lang = 'bn'
export const NAMESPACES = [
  'common',
  'nav',
  'errors',
  'validation',
  'auth',
  'audit',
  'files',
  'iam',
  'geo',
  'settings',
  'person',
  'fleet',
  'applications',
  'profiles',
  'citizen',
  'approvals',
  'fitness',
  'police',
  'registration',
  'appeals',
  'notify',
  'finance',
  'manufacturer',
  'dashboard',
  'map',
  'licences',
  'appointments',
  'committees',
  'driving',
  'assistant',
  'tags',
  'homepage',
] as const

export function isLang(value: unknown): value is Lang {
  return value === 'bn' || value === 'en'
}

export function readStoredLang(): Lang {
  try {
    const raw = window.localStorage.getItem(LANG_STORAGE_KEY)
    return isLang(raw) ? raw : DEFAULT_LANG
  } catch {
    return DEFAULT_LANG
  }
}

function applyHtmlLang(lng: string) {
  document.documentElement.lang = lng
}

export async function changeLanguage(lang: Lang): Promise<void> {
  await i18n.changeLanguage(lang)
  try {
    window.localStorage.setItem(LANG_STORAGE_KEY, lang)
  } catch {
    /* storage unavailable: keep the choice for this session only */
  }
}

export function initI18n(initial: Lang = readStoredLang()) {
  if (!i18n.isInitialized) {
    void i18n.use(initReactI18next).init({
      resources,
      lng: initial,
      fallbackLng: DEFAULT_LANG,
      supportedLngs: [...LANGS],
      ns: [...NAMESPACES],
      defaultNS: 'common',
      interpolation: {
        escapeValue: false,
        // the city's words in the strings (X2.5): today's until the server's arrive (CityProvider)
        defaultVariables: cityVariables(DEFAULT_CITY, initial),
      },
      initAsync: false,
    })
    i18n.on('languageChanged', applyHtmlLang)
    followLanguage()
  }
  applyHtmlLang(i18n.language)
  return i18n
}

export default i18n
