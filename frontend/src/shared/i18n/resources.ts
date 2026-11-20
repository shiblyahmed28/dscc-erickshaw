import bnCommon from '@/locales/bn/common.json'
import bnErrors from '@/locales/bn/errors.json'
import bnNav from '@/locales/bn/nav.json'
import bnValidation from '@/locales/bn/validation.json'
import enCommon from '@/locales/en/common.json'
import enErrors from '@/locales/en/errors.json'
import enNav from '@/locales/en/nav.json'
import enValidation from '@/locales/en/validation.json'

export const resources = {
  bn: { common: bnCommon, nav: bnNav, errors: bnErrors, validation: bnValidation },
  en: { common: enCommon, nav: enNav, errors: enErrors, validation: enValidation },
} as const
