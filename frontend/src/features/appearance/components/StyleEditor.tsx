import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { Button } from '@/shared/components/ui/button'
import { loadFonts } from '@/shared/style/fonts/loaders'
import type { UiStyle } from '@/shared/style/styles'
import { useSaveTheme } from '../api/appearanceApi'
import { contrastRows } from '../lib/contrast'
import type { ThemesResponse, TokenGroup, TokenValues } from '../types'
import { ContrastList } from './ContrastList'
import { HistoryDialog } from './HistoryDialog'
import { ColourToken, FontToken, RadiusToken, SizeToken } from './TokenField'
import { ThemePreview } from './ThemePreview'

const COLOUR_GROUPS: TokenGroup[] = ['base', 'brand', 'status']

/** The colours, fonts and corners of one style, with a live preview, the contrast list and the
 * draft / publish / history actions. */
export function StyleEditor({ style, meta }: { style: UiStyle; meta: ThemesResponse }) {
  const { t } = useTranslation('settings')
  const apiError = useApiError()
  const access = useAccess()
  const { saveDraft, publish } = useSaveTheme(style)
  const defaults = meta.defaults[style]
  const stored = meta.styles[style]
  const start = stored.draft ?? stored.published
  const [tokens, setTokens] = useState<TokenValues>({ ...defaults, ...(start?.tokens ?? {}) })
  const [based, setBased] = useState<number | null>(stored.draft?.based_on_version ?? null)
  const [history, setHistory] = useState(false)

  const rows = useMemo(
    () => contrastRows(meta.pairs, tokens, defaults),
    [meta.pairs, tokens, defaults],
  )
  const failing = rows.filter((r) => !r.ok).length
  const set = (key: string, value: string | number) => setTokens((c) => ({ ...c, [key]: value }))

  // the preview shows the fonts being chosen, so they are fetched as they are picked
  const fontIds = [tokens['font-head'], tokens['font-sans'], tokens['font-num']].map(String)
  const fontKey = fontIds.join()
  useEffect(() => loadFonts(fontKey.split(',')), [fontKey])

  const body = { tokens, based_on_version: based }
  const unsaved =
    JSON.stringify(tokens) !== JSON.stringify({ ...defaults, ...(start?.tokens ?? {}) })

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <section className="grid gap-4 rounded-xl border border-line bg-surface p-4">
        {COLOUR_GROUPS.map((group) => (
          <div key={group} className="grid gap-0.5">
            <h4 className="m-0 mb-1 text-sm font-semibold">{t(`appearance.group.${group}`)}</h4>
            {meta.tokens
              .filter((d) => d.group === group)
              .map((d) => (
                <ColourToken
                  key={d.key}
                  def={d}
                  value={String(tokens[d.key])}
                  onChange={(v) => set(d.key, v)}
                />
              ))}
          </div>
        ))}
        <div className="grid gap-3">
          <h4 className="m-0 text-sm font-semibold">{t('appearance.group.font')}</h4>
          <div className="grid gap-3 sm:grid-cols-2">
            {meta.tokens
              .filter((d) => d.kind === 'font')
              .map((d) => (
                <FontToken
                  key={d.key}
                  def={d}
                  fonts={meta.fonts}
                  value={String(tokens[d.key])}
                  onChange={(v) => set(d.key, v)}
                />
              ))}
            {meta.tokens
              .filter((d) => d.kind === 'radius')
              .map((d) => (
                <RadiusToken
                  key={d.key}
                  def={d}
                  max={meta.radius_max}
                  value={Number(tokens[d.key])}
                  onChange={(v) => set(d.key, v)}
                />
              ))}
            {meta.tokens
              .filter((d) => d.kind === 'size')
              .map((d) => (
                <SizeToken
                  key={d.key}
                  def={d}
                  value={String(tokens[d.key])}
                  onChange={(v) => set(d.key, v)}
                />
              ))}
          </div>
        </div>
        <div className="grid gap-1">
          <h4 className="m-0 text-sm font-semibold">{t('appearance.contrast.title')}</h4>
          <ContrastList rows={rows} />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            onClick={() => {
              setTokens({ ...defaults })
              setBased(null)
            }}
          >
            {t('appearance.actions.reset')}
          </Button>
          <Button
            variant="outline"
            disabled={saveDraft.isPending}
            onClick={() =>
              saveDraft.mutate(body, {
                onSuccess: () => toast.success(t('appearance.actions.draftSaved')),
                onError: (e) => toast.error(apiError(e)),
              })
            }
          >
            {t('appearance.actions.saveDraft')}
          </Button>
          <Button
            disabled={failing > 0 || publish.isPending || !access.has('appearance.publish')}
            onClick={() =>
              publish.mutate(body, {
                onSuccess: () => toast.success(t('appearance.actions.published')),
                onError: (e) => toast.error(apiError(e)),
              })
            }
          >
            {t('appearance.actions.publish')}
          </Button>
          <Button variant="ghost" onClick={() => setHistory(true)}>
            {t('appearance.actions.history')}
          </Button>
        </div>
        <p className="m-0 text-[12.5px] text-muted">
          {failing > 0
            ? t('appearance.actions.blocked', { count: failing })
            : t('appearance.actions.note')}
          {unsaved ? ` ${t('appearance.actions.unsaved')}` : ''}
        </p>
      </section>
      <div className="sticky top-20 grid gap-2">
        <ThemePreview tokens={tokens} meta={meta} style={style} />
      </div>
      <HistoryDialog
        style={style}
        open={history}
        onClose={() => setHistory(false)}
        onRestored={(restored, version) => {
          setTokens({ ...defaults, ...restored })
          setBased(version)
        }}
      />
    </div>
  )
}
