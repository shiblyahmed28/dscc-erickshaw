import { useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { useMe } from '@/shared/auth/useMe'
import { useUiStyle } from './context'
import { PREFERENCES_QUERY_KEY } from './preferences'
import { isUiStyle } from './styles'

/** After sign-in the style saved on the account wins over what this browser remembers, so a
 * user's choice follows them to another browser. */
export function UiStyleSync() {
  const me = useMe()
  const { adopt } = useUiStyle()
  const id = me.data?.id
  const saved = useQuery({
    queryKey: [...PREFERENCES_QUERY_KEY, id],
    queryFn: () => apiFetch<{ ui_style: string }>('/iam/me/preferences/'),
    enabled: Boolean(id),
    staleTime: Infinity,
  })
  const value = saved.data?.ui_style

  useEffect(() => {
    if (typeof value !== 'string') return
    adopt(isUiStyle(value) ? value : null)
  }, [value, adopt])

  return null
}
