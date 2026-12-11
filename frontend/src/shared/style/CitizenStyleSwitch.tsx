import { useContext } from 'react'
import { AuthContext } from 'react-oidc-context'
import { UiStyleSwitch } from './UiStyleSwitch'

/** The switch for a signed-in citizen (footer and profile); public pages show the default. */
export function CitizenStyleSwitch({ className }: { className?: string }) {
  const auth = useContext(AuthContext)
  if (!auth?.isAuthenticated) return null
  return <UiStyleSwitch {...(className ? { className } : {})} />
}
