import bnAudit from '@/locales/bn/audit.json'
import bnAuth from '@/locales/bn/auth.json'
import bnCommon from '@/locales/bn/common.json'
import bnErrors from '@/locales/bn/errors.json'
import bnFiles from '@/locales/bn/files.json'
import bnIam from '@/locales/bn/iam.json'
import bnNav from '@/locales/bn/nav.json'
import bnValidation from '@/locales/bn/validation.json'
import enAudit from '@/locales/en/audit.json'
import enAuth from '@/locales/en/auth.json'
import enCommon from '@/locales/en/common.json'
import enErrors from '@/locales/en/errors.json'
import enFiles from '@/locales/en/files.json'
import enIam from '@/locales/en/iam.json'
import enNav from '@/locales/en/nav.json'
import enValidation from '@/locales/en/validation.json'

export const resources = {
  bn: {
    common: bnCommon,
    nav: bnNav,
    errors: bnErrors,
    validation: bnValidation,
    auth: bnAuth,
    audit: bnAudit,
    files: bnFiles,
    iam: bnIam,
  },
  en: {
    common: enCommon,
    nav: enNav,
    errors: enErrors,
    validation: enValidation,
    auth: enAuth,
    audit: enAudit,
    files: enFiles,
    iam: enIam,
  },
} as const
