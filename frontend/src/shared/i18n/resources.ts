import bnAuth from '@/locales/bn/auth.json'
import bnCommon from '@/locales/bn/common.json'
import bnErrors from '@/locales/bn/errors.json'
import bnNav from '@/locales/bn/nav.json'
import bnValidation from '@/locales/bn/validation.json'
import enAuth from '@/locales/en/auth.json'
import enCommon from '@/locales/en/common.json'
import enErrors from '@/locales/en/errors.json'
import enNav from '@/locales/en/nav.json'
import enValidation from '@/locales/en/validation.json'

export const resources = {
  bn: { common: bnCommon, nav: bnNav, errors: bnErrors, validation: bnValidation, auth: bnAuth },
  en: { common: enCommon, nav: enNav, errors: enErrors, validation: enValidation, auth: enAuth },
} as const
