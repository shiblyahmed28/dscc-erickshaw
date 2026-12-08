import { useQuery } from '@tanstack/react-query'
import { useAuth } from 'react-oidc-context'
import { apiFetch } from '@/shared/api/client'

export interface Me {
  id: string
  /** TEMPORARY (ADR-X93): demonstrations may book past dates and finish visits early. */
  demo_any_inspection_date?: boolean
  email: string
  full_name_bn: string
  full_name_en: string
  designation_bn?: string
  designation_en?: string
  /** The real rank (e.g. inspector); roles decide access, this is what the person is. */
  rank_bn?: string
  rank_en?: string
  /** Header data (W1.1): who the user works for, the roles in force, the posting zone or office. */
  organisation?: {
    id: string
    code: string
    kind: 'DSCC' | 'POLICE' | 'TREASURY' | 'MANUFACTURER' | 'COMMITTEE' | 'CITIZEN'
    name_bn: string
    name_en: string
    header_text_bn: string
    header_text_en: string
    logo_url: string | null
  } | null
  contacts?: { email: boolean; mobile: boolean }
  roles?: { code: string; name_bn: string; name_en: string }[]
  unit?: { type: string; name_bn: string; name_en: string } | null
  user_type: 'STAFF' | 'CITIZEN'
  preferred_language: 'BN' | 'EN'
  preferred_theme: 'DSCC' | 'LIGHT' | 'DARK'
  /** Permission codes the user holds today (docs/RBAC.md). */
  permissions: string[]
  /** Narrowed grants per code; codes held for all of DSCC are in `all_scope_codes` instead. */
  scopes: Record<string, { type: 'OP_ZONE' | 'WARD' | 'OFFICE'; ids: string[] }[]>
  all_scope_codes: string[]
  /** True only for the super administrator (back-dating controls; the API enforces it). */
  is_super_admin: boolean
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
