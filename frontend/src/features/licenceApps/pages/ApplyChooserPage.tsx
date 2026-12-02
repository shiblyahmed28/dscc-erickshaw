import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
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
// the manufacturer licence opens online with its form (X5); until then the card says so
const NOT_YET: CitizenLicenceAppType[] = ['MANUFACTURER_LICENCE']

/** Citizen "নতুন আবেদন" (X3.2): e-rickshaw registration or one of three licences. A licence
 * application starts with its fee (the form opens after payment). */
export default function ApplyChooserPage() {
  const { t } = useTranslation('licences')
  const apiError = useApiError()
  const navigate = useNavigate()
  const start = useStartLicenceApp()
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
          <li key={type} className={card}>
            <div>
              <h2 className="m-0 text-base font-semibold">
                {t(`apps.chooser.cards.${type}.title`)}
              </h2>
              <p className="m-0 text-sm text-muted">{t(`apps.chooser.cards.${type}.body`)}</p>
            </div>
            <Button
              className="min-h-11 justify-self-start"
              disabled={start.isPending || NOT_YET.includes(type)}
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
              {NOT_YET.includes(type) ? t('apps.chooser.soon') : t('apps.chooser.start')}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}
