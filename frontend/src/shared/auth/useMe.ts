import { useQuery } from '@tanstack/react-query'
import { useAuth } from 'react-oidc-context'
import { apiFetch } from '@/shared/api/client'

export interface Me {
  id: string
  email: string
  full_name_bn: string
  full_name_en: string
  user_type: 'STAFF' | 'CITIZEN'
  preferred_language: 'BN' | 'EN'
  preferred_theme: 'DSCC' | 'LIGHT' | 'DARK'
  permissions: string[]
  scopes: Record<string, string[]>
}

/** The signed-in user from `GET /api/v1/iam/me/` (only fetched when authenticated). */
export function useMe() {
  const auth = useAuth()
  return useQuery({
    queryKey: ['iam', 'me', auth.user?.profile.sub],
    queryFn: () => apiFetch<Me>('/iam/me/'),
    enabled: auth.isAuthenticated,
    staleTime: 5 * 60_000,
  })
}

export function displayName(me: Me | undefined, lang: 'bn' | 'en'): string {
  if (!me) return ''
  const preferred = lang === 'bn' ? me.full_name_bn : me.full_name_en
  const other = lang === 'bn' ? me.full_name_en : me.full_name_bn
  return preferred || other || me.email
}
