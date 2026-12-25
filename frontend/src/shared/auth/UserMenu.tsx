import { useContext } from 'react'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { AuthContext, useAuth } from 'react-oidc-context'
import { LogOut, UserCircle } from 'lucide-react'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import { headerDetails } from './headerDetails'
import { displayName, useMe } from './useMe'
import { StyleButton } from '@/shared/style/StyleButton'
import { CHOICE_KEY, writeItem } from '@/shared/style/styles'

function SignedIn({
  profileHref,
  detailed,
  compact,
  avatarTestId,
}: {
  profileHref?: string
  detailed?: boolean
  compact?: boolean
  avatarTestId?: string
}) {
  const auth = useAuth()
  const lang = useLang()
  const { t } = useTranslation('auth')
  const queryClient = useQueryClient()
  const me = useMe()
  const name = displayName(me.data, lang) || auth.user?.profile.email || ''
  const details = detailed ? headerDetails(me.data, lang) : []

  const signOut = () => {
    queryClient.clear()
    // the next person on this browser must not inherit the look this account chose
    writeItem(CHOICE_KEY, null)
    void auth.signoutRedirect()
  }

  if (compact) {
    // the poth bar: the initial in a yellow circle (opens the profile), the style and the sign-out
    const initial = Array.from(name.trim())[0] ?? ''
    return (
      <div
        className="flex shrink-0 items-center gap-1 text-[13.5px] max-[420px]:gap-0"
        aria-label={t('userMenu.label')}
      >
        <Link
          to={profileHref ?? '/profile'}
          data-testid={avatarTestId ?? 'user-name'}
          data-slot="avatar"
          aria-label={name}
          title={name}
          className="grid size-9 shrink-0 place-items-center rounded-full bg-signal font-bold text-signal-ink no-underline"
        >
          {initial}
        </Link>
        <StyleButton />
        <Button
          variant="ghost"
          size="icon-sm"
          className="text-inherit hover:text-inherit"
          aria-label={t('signOut')}
          title={t('signOut')}
          onClick={signOut}
        >
          <LogOut aria-hidden />
        </Button>
      </div>
    )
  }

  return (
    <div className="flex items-center gap-2 text-[13.5px]" aria-label={t('userMenu.label')}>
      <UserCircle aria-hidden className="size-[34px]" />
      <div className="grid min-w-0 leading-tight">
        {profileHref ? (
          <Link
            to={profileHref}
            data-testid="user-name"
            className="max-w-[24ch] truncate font-semibold text-inherit underline-offset-2 hover:underline"
          >
            {name}
          </Link>
        ) : (
          <span data-testid="user-name" className="max-w-[24ch] truncate">
            {name}
          </span>
        )}
        {details.length > 0 ? (
          <span
            data-testid="user-box-details"
            className="max-w-[34ch] truncate text-[12px] opacity-80 max-[640px]:hidden"
            title={details.join(' · ')}
          >
            {details.join(' · ')}
          </span>
        ) : null}
      </div>
      {detailed ? <StyleButton /> : null}
      <Button
        variant="ghost"
        size="sm"
        className="text-inherit hover:text-inherit"
        onClick={signOut}
      >
        <LogOut aria-hidden />
        {t('signOut')}
      </Button>
    </div>
  )
}

/** Name + "Sign out" when signed in; a neutral label when no auth provider/user (tests, public pages). */
export function UserMenu({
  profileHref,
  detailed,
  compact,
  avatarTestId,
}: {
  profileHref?: string
  detailed?: boolean
  compact?: boolean
  /** Test id of the compact avatar; a layout that draws two menus gives one of them another. */
  avatarTestId?: string
} = {}) {
  const ctx = useContext(AuthContext)
  const { t } = useTranslation('common')
  if (ctx?.isAuthenticated)
    return (
      <SignedIn
        {...(profileHref ? { profileHref } : {})}
        {...(detailed ? { detailed } : {})}
        {...(compact ? { compact } : {})}
        {...(avatarTestId ? { avatarTestId } : {})}
      />
    )
  return (
    <div className="flex items-center gap-2 text-[13.5px]">
      <UserCircle aria-hidden className="size-[34px]" />
      <span>{t('user.notSignedIn')}</span>
    </div>
  )
}
