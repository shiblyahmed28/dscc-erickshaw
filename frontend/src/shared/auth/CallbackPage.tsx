import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useAuth } from 'react-oidc-context'
import { LoadingState } from '@/shared/components/LoadingState'
import { ErrorState } from '@/shared/components/ErrorState'
import { useLang } from '@/shared/i18n/useLang'
import { loginExtraParams, NEXT_LOGIN_KEY, type NamedAccount } from './oidcConfig'

/** `/<app>/auth/callback`: the provider has already exchanged the code; just route onwards. */
export function CallbackPage({ fallback = '/' }: { fallback?: string }) {
  const auth = useAuth()
  const navigate = useNavigate()
  const lang = useLang()
  const { t } = useTranslation('auth')
  const leaving = useRef(false)

  useEffect(() => {
    if (auth.isAuthenticated && !leaving.current) {
      const wanted = auth.user?.state as Partial<NamedAccount> | undefined
      if (wanted?.account && wanted.account !== auth.user?.profile.sub) {
        // this browser still held somebody else's session: end it, then sign the right person in
        leaving.current = true
        window.sessionStorage.setItem(NEXT_LOGIN_KEY, wanted.login ?? '')
        void auth.signoutRedirect()
        return
      }
      const target = window.sessionStorage.getItem('dscc.returnTo')
      window.sessionStorage.removeItem('dscc.returnTo')
      // returnTo is a full path incl. the app base; the router wants it relative to the basename.
      const base = auth.settings.redirect_uri.replace(/\/auth\/callback$/, '')
      const basePath = new URL(base).pathname
      const relative = target?.startsWith(basePath)
        ? target.slice(basePath.length) || '/'
        : fallback
      void navigate(relative, { replace: true })
    }
  }, [auth, fallback, navigate])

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
