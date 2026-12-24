import { UserManager, type SigninSilentArgs, type User } from 'oidc-client-ts'

let renewing: Promise<User | null> | null = null

/**
 * One renewal at a time, shared by everyone who asks while it runs.
 *
 * Keycloak takes each refresh token once (`revokeRefreshToken`) and answers a second use by ending
 * the session. The expiry timer and every request that met a 401 all ask for a renewal, together
 * when a laptop wakes up; two calls with the same token signed the person out and lost their form.
 */
export class SharedRenewalUserManager extends UserManager {
  override signinSilent(args?: SigninSilentArgs): Promise<User | null> {
    renewing ??= super.signinSilent(args).finally(() => {
      renewing = null
    })
    return renewing
  }
}
