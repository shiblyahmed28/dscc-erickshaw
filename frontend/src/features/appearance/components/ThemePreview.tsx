import { useTranslation } from 'react-i18next'
import { StatusChip } from '@/shared/components/StatusChip'
import type { UiStyle } from '@/shared/style/styles'
import { previewVars } from '../lib/previewVars'
import type { ThemesResponse, TokenValues } from '../types'

/** A small officer page and a citizen card in the draft's colours, fonts and corners. */
export function ThemePreview({
  tokens,
  meta,
  style,
}: {
  tokens: TokenValues
  meta: Pick<ThemesResponse, 'tokens' | 'fonts' | 'base_px'>
  style: UiStyle
}) {
  const { t } = useTranslation('settings')
  const head = { fontFamily: 'var(--font-head)' }
  return (
    <div
      data-testid="theme-preview"
      style={{
        ...previewVars(tokens, meta, style),
        fontFamily: 'var(--font-sans)',
        fontSize: 'var(--font-size-base)',
      }}
      className="overflow-hidden rounded-xl border border-line bg-canvas text-ink"
    >
      <div className="flex items-center gap-4 bg-top px-4 py-2.5 text-top-ink">
        <b style={head}>{t('appearance.preview.brand')}</b>
        <span className="font-semibold underline underline-offset-4">
          {t('appearance.preview.dashboard')}
        </span>
        <span>{t('appearance.preview.applications')}</span>
        <span>{t('appearance.preview.registrations')}</span>
      </div>
      <div className="grid grid-cols-[110px_1fr]">
        <div className="grid content-start gap-1 bg-side p-2 text-[13px] text-side-ink">
          <span className="rounded-md bg-side-active px-2 py-1 font-semibold">
            {t('appearance.preview.dashboard')}
          </span>
          <span className="px-2 py-1">{t('appearance.preview.applications')}</span>
          <span className="px-2 py-1">{t('appearance.preview.registrations')}</span>
        </div>
        <div className="grid gap-3 p-4">
          <h4 className="m-0 text-xl font-semibold" style={head}>
            {t('appearance.preview.greeting')}
          </h4>
          <p className="m-0 text-sm text-muted">{t('appearance.preview.hint')}</p>
          <div className="grid gap-1 rounded-xl border border-line bg-surface p-3 text-sm">
            <div className="flex items-center justify-between gap-2">
              <span className="font-num" style={{ fontFamily: 'var(--font-num)' }}>
                APP-2026-004512
              </span>
              <StatusChip variant="warning">{t('appearance.preview.review')}</StatusChip>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span style={{ fontFamily: 'var(--font-num)' }}>DL-2026-001377</span>
              <StatusChip variant="good">{t('appearance.preview.approved')}</StatusChip>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span style={{ fontFamily: 'var(--font-num)' }}>GR-2026-000219</span>
              <StatusChip variant="critical">{t('appearance.preview.late')}</StatusChip>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className="rounded-md bg-primary px-3 py-1.5 text-sm font-semibold text-primary-ink">
              {t('appearance.preview.approve')}
            </span>
            <span className="rounded-md border border-line bg-surface px-3 py-1.5 text-sm font-semibold">
              {t('appearance.preview.pick')}
            </span>
            <span className="rounded-md bg-signal px-3 py-1.5 text-sm font-semibold text-signal-ink">
              {t('appearance.preview.now')}
            </span>
          </div>
        </div>
      </div>
      <div className="border-t border-line bg-surface p-3 text-sm">
        <b style={head}>{t('appearance.preview.citizen')}</b>
        <p className="m-0 text-muted">{t('appearance.preview.citizenHint')}</p>
      </div>
    </div>
  )
}
