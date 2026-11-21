import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useSimilarPersons, type SimilarQuery } from '../api/personApi'

/** "Is this the same person?": existing records with the same name and birth date or the same
 * mobile. Only a hint for entries without a NID; it never stops anyone from saving. */
export function SimilarPeople({ query }: { query: SimilarQuery }) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const q = useSimilarPersons(query)
  const rows = q.data ?? []
  if (rows.length === 0) return null
  return (
    <div role="status" className="grid gap-2 rounded-xl border border-warn bg-warn/10 p-3">
      <p className="m-0 text-sm font-semibold">{t('similar.title')}</p>
      <ul className="m-0 grid list-none gap-1 p-0 text-sm">
        {rows.map((p) => (
          <li key={p.id} className="flex flex-wrap items-center gap-2">
            <Link to={`/persons/${p.id}`} className="font-semibold">
              {pickLang(p as unknown as Record<string, unknown>, 'name', lang)}
            </Link>
            <span className="text-xs text-muted">
              {[p.owner_no, p.driver_no, p.has_nid ? p.nid_masked : t('nid.missing')]
                .filter(Boolean)
                .map((v) => (lang === 'bn' ? toBnDigits(String(v)) : String(v)))
                .join(' · ')}
            </span>
          </li>
        ))}
      </ul>
      <p className="m-0 text-xs text-muted">{t('similar.note')}</p>
    </div>
  )
}
