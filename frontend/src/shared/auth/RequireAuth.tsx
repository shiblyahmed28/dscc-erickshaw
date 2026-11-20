import { useEffect, useRef, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { hasAuthParams, useAuth } from 'react-oidc-context'
import { LoadingState } from '@/shared/components/LoadingState'
import { ErrorState } from '@/shared/components/ErrorState'
import { useLang } from '@/shared/i18n/useLang'
import { loginExtraParams } from './oidcConfig'

/** Renders children only for a signed-in user; otherwise redirects to Keycloak (once). */
export function RequireAuth({ children }: { children: ReactNode }) {
  const auth = useAuth()
  const lang = useLang()
  const { t } = useTranslation('auth')
  const redirected = useRef(false)

  const needsLogin =
    !auth.isAuthenticated &&
    !auth.isLoading &&
    !auth.activeNavigator &&
    !auth.error &&
    !hasAuthParams()

  useEffect(() => {
    if (needsLogin && !redirected.current) {
      redirected.current = true
      void auth.signinRedirect({
        state: { returnTo: window.location.pathname + window.location.search },
        extraQueryParams: loginExtraParams(lang),
      })
    }
  }, [needsLogin, auth, lang])

  if (auth.isAuthenticated) return <>{children}</>
  if (auth.error) {
    return (
      <div className="mx-auto max-w-xl p-6">
        <ErrorState
          title={t('error.title')}
          message={t('error.body')}
          onRetry={() => void auth.signinRedirect({ extraQueryParams: loginExtraParams(lang) })}
        />
      </div>
    )
  }
  return <LoadingState label={t('signingIn')} />
}
