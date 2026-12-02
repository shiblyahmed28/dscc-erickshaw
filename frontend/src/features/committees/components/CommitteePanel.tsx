import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { openMinutes, useRounds } from '../api/committeeApi'

/** The committee rounds of an application, on the officer review page (X3.4). */
export function CommitteePanel({ applicationId }: { applicationId: string }) {
  const { t } = useTranslation('committees')
  const lang = useLang()
  const apiError = useApiError()
  const q = useRounds({ application: applicationId })
  const rounds = q.data ?? []
  if (rounds.length === 0) return null
  return (
    <section
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      aria-labelledby="committee-panel"
    >
      <h2 id="committee-panel" className="m-0 text-base font-semibold">
        {t('panel')}
      </h2>
      <ul className="m-0 grid list-none gap-1 p-0">
        {rounds.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-2">
            <Link
              to={`/committee/rounds/${r.id}`}
              className="inline-block min-h-11 content-center underline"
            >
              {t('round.number', { n: formatNumber(r.number, lang) })} ·{' '}
              {t(`roundPurpose.${r.purpose}`)} · {t(`status.${r.status}`)}
              {r.decision ? ` · ${t(`choice.${r.decision}`)}` : ''}
            </Link>
            {r.status === 'DECIDED' || r.status === 'CLOSED' ? (
              <Button
                variant="outline"
                className="min-h-11"
                onClick={() => void openMinutes(r.id).catch((e) => toast.error(apiError(e)))}
              >
                {t('round.minutes')}
              </Button>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  )
}
