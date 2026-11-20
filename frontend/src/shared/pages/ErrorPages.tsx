import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'

function Page({ kind }: { kind: 'notFound' | 'forbidden' }) {
  const { t } = useTranslation(['errors', 'common'])
  return (
    <div className="grid place-items-center gap-3 py-16 text-center">
      <p aria-hidden className="m-0 text-5xl font-bold text-muted">
        {kind === 'notFound' ? '404' : '403'}
      </p>
      <h2 className="m-0 text-2xl font-semibold">{t(`errors:${kind}.title`)}</h2>
      <p className="m-0 max-w-prose text-muted">{t(`errors:${kind}.body`)}</p>
      <Button asChild>
        <Link to="/">{t('common:action.backHome')}</Link>
      </Button>
    </div>
  )
}

export const NotFoundPage = () => <Page kind="notFound" />
export const ForbiddenPage = () => <Page kind="forbidden" />
