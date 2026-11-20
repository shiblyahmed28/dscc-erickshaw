import { WebStorageStateStore, type UserManagerSettings } from 'oidc-client-ts'

export type AuthApp = 'officer' | 'citizen' | 'field'

export const CLIENT_IDS: Record<AuthApp, string> = {
  officer: 'officer-portal',
  citizen: 'citizen-portal',
  field: 'field-app',
}

/** Base path of each app (must match the Nginx location, the router basename and the Keycloak client). */
export const APP_BASE: Record<AuthApp, string> = {
  officer: '/officer',
  citizen: '/citizen',
  field: '/field',
}

/** OIDC Authorization Code + PKCE (S256, default in oidc-client-ts) against realm `dscc`. */
export function makeOidcConfig(app: AuthApp): UserManagerSettings {
  const keycloak = import.meta.env.VITE_KEYCLOAK_URL ?? 'http://localhost:8081'
  const realm = import.meta.env.VITE_KEYCLOAK_REALM ?? 'dscc'
  const origin = window.location.origin
  const base = `${origin}${APP_BASE[app]}`
  return {
    authority: `${keycloak}/realms/${realm}`,
    client_id: CLIENT_IDS[app],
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
