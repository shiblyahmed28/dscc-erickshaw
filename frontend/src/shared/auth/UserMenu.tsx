import { useContext } from 'react'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { AuthContext, useAuth } from 'react-oidc-context'
import { LogOut, UserCircle } from 'lucide-react'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import { displayName, useMe } from './useMe'

function SignedIn({ profileHref }: { profileHref?: string }) {
  const auth = useAuth()
  const lang = useLang()
  const { t } = useTranslation('auth')
  const queryClient = useQueryClient()
  const me = useMe()
  const name = displayName(me.data, lang) || auth.user?.profile.email || ''

  return (
    <div className="flex items-center gap-2 text-[13.5px]" aria-label={t('userMenu.label')}>
      <UserCircle aria-hidden className="size-[34px]" />
      {profileHref ? (
        <Link
          to={profileHref}
          data-testid="user-name"
          className="max-w-[16ch] truncate text-inherit underline-offset-2 hover:underline"
        >
          {name}
        </Link>
      ) : (
        <span data-testid="user-name" className="max-w-[16ch] truncate">
          {name}
        </span>
      )}
      <Button
        variant="ghost"
        size="sm"
        className="text-inherit hover:text-inherit"
        onClick={() => {
          queryClient.clear()
          void auth.signoutRedirect()
        }}
      >
        <LogOut aria-hidden />
        {t('signOut')}
      </Button>
    </div>
  )
}

/** Name + "Sign out" when signed in; a neutral label when no auth provider/user (tests, public pages). */
export function UserMenu({ profileHref }: { profileHref?: string } = {}) {
  const ctx = useContext(AuthContext)
  const { t } = useTranslation('common')
  if (ctx?.isAuthenticated) return <SignedIn {...(profileHref ? { profileHref } : {})} />
  return (
    <div className="flex items-center gap-2 text-[13.5px]">
      <UserCircle aria-hidden className="size-[34px]" />
      <span>{t('user.notSignedIn')}</span>
    </div>
  )
}
