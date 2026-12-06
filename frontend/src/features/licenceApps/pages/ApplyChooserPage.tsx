import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { type CitizenLicenceAppType, useStartLicenceApp } from '../api/licenceAppApi'

const LICENCE_CARDS: CitizenLicenceAppType[] = [
  'DRIVING_LICENCE',
  'GARAGE_LICENCE',
  'MANUFACTURER_LICENCE',
]

/** The `?kind=` of a link from the public homepage (H1) → the licence card it points at. A licence
 * is never started by a link (starting one creates a record and an invoice): the card is only
 * marked, and the citizen presses its button. */
const KIND_TO_TYPE: Record<string, CitizenLicenceAppType> = {
  driving: 'DRIVING_LICENCE',
  garage: 'GARAGE_LICENCE',
  manufacturer: 'MANUFACTURER_LICENCE',
}

/** Citizen "নতুন আবেদন" (X3.2): e-rickshaw registration or one of three licences. A licence
 * application starts with its fee (the form opens after payment). */
export default function ApplyChooserPage() {
  const { t } = useTranslation('licences')
  const apiError = useApiError()
  const navigate = useNavigate()
  const start = useStartLicenceApp()
  const [params] = useSearchParams()
  const kind = params.get('kind')
  // the homepage's e-rickshaw card goes straight to the e-rickshaw registration
  if (kind === 'erickshaw') return <Navigate to="/apply/erickshaw" replace />
  const chosen = kind ? KIND_TO_TYPE[kind] : undefined
  const card = 'grid content-between gap-3 rounded-xl border border-line bg-surface p-4'

  return (
    <div className="grid gap-4">
      <PageHeader title={t('apps.chooser.title')} subtitle={t('apps.chooser.help')} />
      <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2">
        <li className={card}>
          <div>
            <h2 className="m-0 text-base font-semibold">
              {t('apps.chooser.cards.ERICKSHAW.title')}
            </h2>
            <p className="m-0 text-sm text-muted">{t('apps.chooser.cards.ERICKSHAW.body')}</p>
          </div>
          <Button asChild className="min-h-11 justify-self-start">
            <Link to="/apply/erickshaw">{t('apps.chooser.cards.ERICKSHAW.title')}</Link>
          </Button>
        </li>
        {LICENCE_CARDS.map((type) => (
          <li
            key={type}
            className={type === chosen ? `${card} ring-2 ring-ring` : card}
            data-chosen={type === chosen ? 'true' : undefined}
          >
            <div>
              <h2 className="m-0 text-base font-semibold">
                {t(`apps.chooser.cards.${type}.title`)}
              </h2>
              <p className="m-0 text-sm text-muted">{t(`apps.chooser.cards.${type}.body`)}</p>
            </div>
            <Button
              className="min-h-11 justify-self-start"
              disabled={start.isPending}
              aria-label={t(`apps.chooser.cards.${type}.title`)}
              onClick={() =>
                start.mutate(
                  { type },
                  {
                    onSuccess: (app) => void navigate(`/licence-applications/${app.id}`),
                    onError: (e) => toast.error(apiError(e)),
                  },
                )
              }
            >
              {t('apps.chooser.start')}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}
