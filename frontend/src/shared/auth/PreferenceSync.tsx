import { useEffect, useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { changeLanguage, isLang } from '@/shared/i18n'
import { useLang } from '@/shared/i18n/useLang'
import { isSkin, useTheme } from '@/shared/theme/ThemeProvider'
import { useMe, type Me } from './useMe'

/**
 * After login the server preference wins (language/theme are initialised from `/iam/me/`);
 * afterwards every local switch is pushed with PATCH `/iam/me/preferences/` (fire and forget), one
 * at a time, so the last choice is also the last one saved; `keepalive` lets it finish when the tab
 * is closed right after the click.
 *
 * `server` is the last value known to be stored on the server. Local changes are pushed only after
 * the local state has first converged to it, so adopting the server value never PATCHes the stale
 * local value back.
 */
export function PreferenceSync() {
  const me = useMe()
  const lang = useLang()
  const { skin, setSkin } = useTheme()
  const queryClient = useQueryClient()
  const server = useRef<{ lang: string; skin: string } | null>(null)
  const converged = useRef(false)
  const saving = useRef<Promise<unknown>>(Promise.resolve())
  const data = me.data

  useEffect(() => {
    if (!data || server.current) return
    const wantLang = data.preferred_language.toLowerCase()
    const wantSkin = data.preferred_theme.toLowerCase()
    if (!isLang(wantLang) || !isSkin(wantSkin)) return
    server.current = { lang: wantLang, skin: wantSkin }
    if (wantLang !== lang) void changeLanguage(wantLang)
    if (wantSkin !== skin) setSkin(wantSkin)
  }, [data, lang, skin, setSkin])

  useEffect(() => {
    const known = server.current
    if (!known) return
    const inSync = lang === known.lang && skin === known.skin
    if (!converged.current) {
      if (inSync) converged.current = true
      return
    }
    if (inSync) return
    server.current = { lang, skin }
    const push = () =>
      apiFetch<Me>('/iam/me/preferences/', {
        method: 'PATCH',
        body: { preferred_language: lang.toUpperCase(), preferred_theme: skin.toUpperCase() },
        keepalive: true,
      })
    saving.current = saving.current
      .then(push)
      .then((updated) => queryClient.setQueryData(['iam', 'me', updated.id], updated))
      .catch(() => {
        /* preferences are a convenience: the local choice still applies */
      })
  }, [lang, skin, data, queryClient])

  return null
}
