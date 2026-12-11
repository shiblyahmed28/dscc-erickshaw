import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { APPEARANCE_QUERY_KEY } from '@/shared/style/preferences'
import type { UiStyle } from '@/shared/style/styles'
import type { ThemeRow, ThemesResponse, TokenValues } from '../types'

const KEY = ['appearance', 'themes'] as const
const base = (style: UiStyle) => `/core/appearance/themes/${style}`

export function useThemes() {
  return useQuery({
    queryKey: KEY,
    queryFn: () => apiFetch<ThemesResponse>('/core/appearance/themes/'),
  })
}

export function useThemeHistory(style: UiStyle, enabled: boolean) {
  return useQuery({
    queryKey: [...KEY, style, 'history'],
    queryFn: () => apiFetch<{ versions: ThemeRow[] }>(`${base(style)}/history/`),
    enabled,
  })
}

/** Save the form as the caller's draft; with `publish`, make it the published look. */
export function useSaveTheme(style: UiStyle) {
  const qc = useQueryClient()
  const refresh = () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: KEY }),
      qc.invalidateQueries({ queryKey: APPEARANCE_QUERY_KEY }),
    ])
  return {
    saveDraft: useMutation({
      mutationFn: (v: { tokens: TokenValues; based_on_version: number | null }) =>
        apiFetch<ThemeRow>(`${base(style)}/draft/`, { method: 'PUT', body: v }),
      onSuccess: refresh,
    }),
    publish: useMutation({
      mutationFn: async (v: { tokens: TokenValues; based_on_version: number | null }) => {
        await apiFetch<ThemeRow>(`${base(style)}/draft/`, { method: 'PUT', body: v })
        return apiFetch<ThemeRow>(`${base(style)}/publish/`, { method: 'POST' })
      },
      onSuccess: refresh,
    }),
    restore: useMutation({
      mutationFn: (version: number) =>
        apiFetch<ThemeRow>(`${base(style)}/restore/`, { method: 'POST', body: { version } }),
      onSuccess: refresh,
    }),
  }
}

/** `UI_STYLE_DEFAULT` and `UI_STYLE_USER_SWITCH` are ordinary settings (group Appearance). */
export function useSetUiSetting() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: { key: string; value: unknown }) =>
      apiFetch(`/core/settings/${v.key}/versions/`, {
        method: 'POST',
        body: { value: v.value, effective_from: null, reason: 'Appearance editor' },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: APPEARANCE_QUERY_KEY }),
  })
}
