import { UserManager, type User } from 'oidc-client-ts'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeOidcConfig } from './oidcConfig'
import { SharedRenewalUserManager } from './sharedRenewal'

const manager = () =>
  new SharedRenewalUserManager({ ...makeOidcConfig('citizen'), automaticSilentRenew: false })

afterEach(() => vi.restoreAllMocks())

describe('renewing the session', () => {
  it('uses the refresh token once however many ask at the same moment', async () => {
    const user = { access_token: 'new' } as User
    const renew = vi.spyOn(UserManager.prototype, 'signinSilent').mockResolvedValue(user)
    const one = manager()
    const answers = await Promise.all([
      one.signinSilent(),
      one.signinSilent(),
      manager().signinSilent(),
    ])
    expect(answers).toEqual([user, user, user])
    expect(renew).toHaveBeenCalledTimes(1)
  })

  it('renews again the next time, also after a failure', async () => {
    const renew = vi
      .spyOn(UserManager.prototype, 'signinSilent')
      .mockRejectedValueOnce(new Error('network'))
      .mockResolvedValue(null)
    const one = manager()
    await expect(one.signinSilent()).rejects.toThrow('network')
    await one.signinSilent()
    expect(renew).toHaveBeenCalledTimes(2)
  })
})
