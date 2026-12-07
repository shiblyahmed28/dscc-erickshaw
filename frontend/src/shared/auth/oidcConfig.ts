import { WebStorageStateStore, type UserManagerSettings } from 'oidc-client-ts'

export type AuthApp = 'officer' | 'citizen' | 'field'

export const CLIENT_IDS: Record<AuthApp, string> = {
  officer: 'officer-portal',
  citizen: 'citizen-portal',
  field: 'field-app',
}

const LONG_KEY = 'dscc.longSession'

/** Police sign in through the long-session client (30-day SSO, ADR-R-004). Open `/officer/?long=1`
 * once on the device to switch it on (`?long=0` switches it off); a scanned QR then uses it. */
function wantsLongClient(): boolean {
  try {
    const flag = new URLSearchParams(window.location.search).get('long')
    if (flag === '1') window.localStorage.setItem(LONG_KEY, '1')
    if (flag === '0') window.localStorage.removeItem(LONG_KEY)
    return window.localStorage.getItem(LONG_KEY) === '1'
  } catch {
    return false
  }
}

/**
 * The prefix the whole stack is served under, e.g. "" in development and "/erickshaw" in
 * production (H1, docs/DEPLOY_SPECTRUMBD.md). It is read from the same build-time variable as the
 * router's basename (src/shared/mountApp.tsx), so the two never drift apart.
 */
const BASE_PREFIX = (import.meta.env.VITE_BASE_PATH ?? '').replace(/\/+$/, '')

/** Base path of each app (must match the Nginx location, the router basename and the Keycloak client). */
export const APP_BASE: Record<AuthApp, string> = {
  officer: `${BASE_PREFIX}/officer`,
  citizen: `${BASE_PREFIX}/citizen`,
  field: `${BASE_PREFIX}/field`,
}

/** OIDC Authorization Code + PKCE (S256, default in oidc-client-ts) against realm `dscc`. */
export function makeOidcConfig(app: AuthApp): UserManagerSettings {
  // Compose and the production build always set it; the fallback is Keycloak's default port
  const keycloak = import.meta.env.VITE_KEYCLOAK_URL ?? 'http://localhost:8081' // default port
  const realm = import.meta.env.VITE_KEYCLOAK_REALM ?? 'dscc'
  const origin = window.location.origin
  const base = `${origin}${APP_BASE[app]}`
  return {
    authority: `${keycloak}/realms/${realm}`,
    client_id: app === 'officer' && wantsLongClient() ? 'officer-long' : CLIENT_IDS[app],
    redirect_uri: `${base}/auth/callback`,
    post_logout_redirect_uri: `${base}/signed-out`,
    response_type: 'code',
    scope: 'openid profile email',
    // Tokens live in sessionStorage: gone when the tab closes, not shared across tabs.
    userStore: new WebStorageStateStore({ store: window.sessionStorage }),
    stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
    // Refresh-token based silent renewal shortly before the access token expires.
    automaticSilentRenew: true,
    accessTokenExpiringNotificationTimeInSeconds: 60,
    loadUserInfo: false,
    monitorSession: false,
  }
}

/** Keycloak page language follows the app language. */
export function loginExtraParams(lang: string): Record<string, string> {
  return { ui_locales: lang }
}
