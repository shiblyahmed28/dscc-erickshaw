import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { apiFetch } from '@/shared/api/client'
import { useAccess } from '@/shared/auth/useAccess'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

interface Row {
  id: string
  application_no: string | null
}

/** Licences waiting for an officer to issue them: issuing is not an approval task, so without
 * this list "My approvals" did not show them. */
export function WaitingToIssue() {
  const access = useAccess()
  if (!access.has('manufacturer.issue_licence') || !access.has('page.applications')) return null
  return <WaitingList />
}

function WaitingList() {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  const q = useQuery({
    queryKey: ['approvals', 'waitingToIssue'],
    queryFn: () =>
      apiFetch<{ count: number; results: Row[] }>(
        '/workflow/applications/?type=MANUFACTURER_LICENCE&state=AWAITING_ISSUE&page_size=100',
      ),
  })
  if (!q.data?.results?.length) return null
  return (
    <section
      aria-label={t('inbox.waitingToIssue')}
      className="grid gap-2 rounded-xl border border-warn bg-warn/10 p-3"
    >
      <h2 className="m-0 text-base font-semibold">
        {t('inbox.waitingToIssue')} ({formatNumber(q.data.count, lang)})
      </h2>
      <ul className="m-0 grid list-none gap-1 p-0">
        {q.data.results.map((a) => (
          <li key={a.id}>
            <Link to={`/licence-applications/${a.id}`} className="inline-block min-h-6 underline">
              {a.application_no}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
