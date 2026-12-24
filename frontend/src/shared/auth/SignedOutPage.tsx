import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { useAuth } from 'react-oidc-context'
import { Button } from '@/shared/components/ui/button'
import { PageHeader } from '@/shared/components/PageHeader'
import { useLang } from '@/shared/i18n/useLang'
import { loginExtraParams, NEXT_LOGIN_KEY } from './oidcConfig'

/** Where Keycloak sends the browser after logout. */
export function SignedOutPage() {
  const { t } = useTranslation('auth')
  const auth = useAuth()
  const lang = useLang()

  useEffect(() => {
    // a new account's sign-in met somebody else's session (CallbackPage): carry on as the new one
    const login = window.sessionStorage.getItem(NEXT_LOGIN_KEY)
    if (login === null || auth.isLoading) return
    window.sessionStorage.removeItem(NEXT_LOGIN_KEY)
    void auth.signinRedirect({ login_hint: login, extraQueryParams: loginExtraParams(lang) })
  }, [auth, lang])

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
