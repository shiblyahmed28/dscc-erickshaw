import { useTranslation } from 'react-i18next'
import { formatDate, type Lang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { BilingualName } from '../types'

interface Props {
  inspector: BilingualName
  inspectorDesignation: BilingualName
  inspectedAt: string
  countersigner: BilingualName | null
  countersignerDesignation: BilingualName | null
  countersignedAt: string | null
  /** a failed inspection is never countersigned: nothing is waited for */
  noCountersign?: boolean
}

const pick = (v: BilingualName | null, lang: Lang) =>
  v ? ((lang === 'bn' ? v.bn || v.en : v.en || v.bn) ?? '') : ''

const line = (name: BilingualName | null, role: BilingualName | null, lang: Lang) => {
  const n = pick(name, lang)
  if (!n) return '—'
  const r = pick(role, lang)
  return r ? `${n} · ${r}` : n
}

/** Who inspected and who countersigned (R2.1), with their designations and dates. */
export function SignOff({
  inspector,
  inspectorDesignation,
  inspectedAt,
  countersigner,
  countersignerDesignation,
  countersignedAt,
  noCountersign = false,
}: Props) {
  const { t } = useTranslation('fitness')
  const lang = useLang()
  return (
    <dl className="m-0 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2" aria-label={t('signoff.title')}>
      <div>
        <dt className="text-[12.5px] text-muted">{t('signoff.inspector')}</dt>
        <dd className="m-0">
          {line(inspector, inspectorDesignation, lang)}
          <span className="block text-muted">{formatDate(inspectedAt, lang)}</span>
        </dd>
      </div>
      {noCountersign ? null : (
        <div>
          <dt className="text-[12.5px] text-muted">{t('signoff.countersigner')}</dt>
          <dd className="m-0">
            {countersigner
              ? line(countersigner, countersignerDesignation, lang)
              : t('signoff.pending')}
            {countersignedAt ? (
              <span className="block text-muted">{formatDate(countersignedAt, lang)}</span>
            ) : null}
          </dd>
        </div>
      )}
    </dl>
  )
}
