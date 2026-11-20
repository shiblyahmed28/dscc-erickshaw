import { useTranslation } from 'react-i18next'
import { useAuth } from 'react-oidc-context'
import { Button } from '@/shared/components/ui/button'
import { PageHeader } from '@/shared/components/PageHeader'
import { useLang } from '@/shared/i18n/useLang'
import { loginExtraParams } from './oidcConfig'

/** Where Keycloak sends the browser after logout. */
export function SignedOutPage() {
  const { t } = useTranslation('auth')
  const auth = useAuth()
  const lang = useLang()
  return (
    <div className="mx-auto grid max-w-xl gap-4 p-6">
      <PageHeader title={t('signedOut.title')} subtitle={t('signedOut.body')} />
      <div>
        <Button
          onClick={() => void auth.signinRedirect({ extraQueryParams: loginExtraParams(lang) })}
        >
          {t('signIn')}
        </Button>
      </div>
    </div>
  )
}
