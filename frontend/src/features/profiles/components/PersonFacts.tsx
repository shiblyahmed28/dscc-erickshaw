import { useTranslation } from 'react-i18next'
import { NidValue } from '@/features/person/components/NidValue'
import { NidCheckPanel } from '@/features/person/nidCheck/NidCheckPanel'
import { useNidChecks } from '@/features/person/nidCheck/useNidChecks'
import { useAccess } from '@/shared/auth/useAccess'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { OwnerSummary } from '../types'
import { Field } from './parts'

type PersonBlock = OwnerSummary['person']

/** Identity, family and address of a person, all in full (ADR-X01). */
export function PersonFacts({ p, family = true }: { p: PersonBlock; family?: boolean }) {
  const { t } = useTranslation('profiles')
  const { t: tp } = useTranslation('person')
  const lang = useLang()
  const n = (v: number) => formatNumber(v, lang)
  // the API's read permission for a person: others (a police inspector) would only get a 403
  const mayRead = useAccess().hasAny('page.owners', 'page.drivers')
  const checks = useNidChecks(p.person_id, Boolean(p.nid) && mayRead)
  return (
    <>
      <dl className="m-0 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <Field label={t('person.nid')} value={<NidValue nid={p.nid} />} />
        <Field label={t('person.mobile')} value={p.mobile} />
        <Field label={t('person.age')} value={n(p.age)} />
        <Field label={t('person.occupation')} value={p.occupation} />
        {family ? (
          <>
            <Field
              label={t('person.maritalStatus')}
              value={p.marital_status ? tp(`marital.${p.marital_status}`, p.marital_status) : ''}
            />
            <Field
              label={t('person.dependants')}
              value={p.dependants_count === null ? '' : n(p.dependants_count)}
            />
            <Field
              label={t('person.education')}
              value={p.education ? tp(`education.${p.education}`, p.education) : ''}
            />
          </>
        ) : null}
        <Field label={t('person.presentAddress')} value={p.present_address} />
        <Field label={t('person.permanentAddress')} value={p.permanent_address} />
      </dl>
      {p.nid ? (
        <NidCheckPanel
          path={`/person/persons/${p.person_id}/nid-check/`}
          last={checks.data?.[0] ?? null}
        />
      ) : null}
    </>
  )
}
