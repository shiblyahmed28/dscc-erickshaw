import { useEffect, useLayoutEffect, useState, type ReactNode } from 'react'
import { AuthProvider as OidcProvider, useAuth } from 'react-oidc-context'
import { setAuthTokenGetter, setUnauthorizedHandler } from '@/shared/api/client'
import { useLang } from '@/shared/i18n/useLang'
import { loginExtraParams, makeOidcConfig, type AuthApp } from './oidcConfig'
import { SharedRenewalUserManager } from './sharedRenewal'

/** Keeps the API client in step with the current OIDC user (token getter + 401 renew). */
function ApiAuthBridge({ children }: { children: ReactNode }) {
  const auth = useAuth()
  const lang = useLang()
  const user = auth.user
  const { signinSilent, signinRedirect } = auth

  // Layout effect: runs before the children's passive effects, so the first API call (e.g. /iam/me/)
  // already carries the token.
  useLayoutEffect(() => {
    setAuthTokenGetter(() => user?.access_token ?? null)
    return () => setAuthTokenGetter(() => null)
  }, [user])

  useEffect(() => {
    setUnauthorizedHandler(async () => {
      try {
        const renewed = await signinSilent()
        if (renewed?.access_token) return renewed.access_token
      } catch {
        /* fall through to a fresh sign-in */
      }
      await signinRedirect({
        state: { returnTo: window.location.pathname + window.location.search },
        extraQueryParams: loginExtraParams(lang),
      })
      return null
    })
    return () => setUnauthorizedHandler(null)
  }, [signinSilent, signinRedirect, lang])

  return <>{children}</>
}

/**
 * OIDC provider for one app. `react-oidc-context` processes the `?code=&state=` callback itself;
 * we only clean the URL and send the user back to where they were headed.
 */
export function AppAuthProvider({ app, children }: { app: AuthApp; children: ReactNode }) {
  const [userManager] = useState(() => new SharedRenewalUserManager(makeOidcConfig(app)))
  return (
    <OidcProvider
      userManager={userManager}
      onSigninCallback={(user) => {
        const state = user?.state as { returnTo?: string } | undefined
        window.history.replaceState({}, document.title, window.location.pathname)
        if (state?.returnTo) window.sessionStorage.setItem('dscc.returnTo', state.returnTo)
      }}
    >
      <ApiAuthBridge>{children}</ApiAuthBridge>
    </OidcProvider>
  )
}
