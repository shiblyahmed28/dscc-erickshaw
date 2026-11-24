import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import {
  type CardSettings,
  type CardSettingsInput,
  useCardPreview,
  useCardSettings,
  useSaveCardSettings,
} from '../api/settingsApi'

function toBlobUrl(base64: string): string {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))
  return URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' }))
}

function Form({ initial }: { initial: CardSettings }) {
  const { t } = useTranslation('settings')
  const apiError = useApiError()
  const save = useSaveCardSettings()
  const preview = useCardPreview()
  const [f, setF] = useState<CardSettingsInput>({
    background: initial.background,
    size: initial.size,
    show_dates: initial.show_dates,
    crop_marks: initial.crop_marks,
    rules: initial.rules,
  })
  const [url, setUrl] = useState<string | null>(null)
  const set = (patch: CardSettingsInput) => setF((x) => ({ ...x, ...patch }))
  const refresh = () =>
    preview
      .mutateAsync(f)
      .then((r) => setUrl((old) => (old && URL.revokeObjectURL(old), toBlobUrl(r.pdf_base64))))
      .catch((e: unknown) => toast.error(apiError(e)))
  useEffect(() => {
    void refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps -- refresh on the first render only
  }, [])
  const dates = f.show_dates ?? []
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <section className="grid content-start gap-3 rounded-2xl border border-line bg-surface p-4">
        <TextField
          label={t('card.background')}
          type="color"
          value={f.background ?? '#F4EE9A'}
          onChange={(e) => set({ background: e.target.value.toUpperCase() })}
        />
        <Field label={t('card.size')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={f.size}
              onChange={(e) => set({ size: e.target.value as CardSettings['size'] })}
            >
              <option value="A6">{t('card.sizes.A6')}</option>
              <option value="CR80">{t('card.sizes.CR80')}</option>
            </select>
          )}
        </Field>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={!!f.crop_marks}
            onChange={(e) => set({ crop_marks: e.target.checked })}
          />
          {t('card.cropMarks')}
        </label>
        <fieldset className="m-0 grid gap-1 border-0 p-0">
          <legend className="text-sm font-medium">{t('card.dates')}</legend>
          {initial.date_keys.map((k) => (
            <label key={k} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={dates.includes(k)}
                onChange={(e) =>
                  set({
                    show_dates: e.target.checked ? [...dates, k] : dates.filter((d) => d !== k),
                  })
                }
              />
              {t(`card.date.${k}`)}
            </label>
          ))}
        </fieldset>
        <Field label={t('card.rules')} hint={t('card.rulesHint', { max: initial.rules_max_chars })}>
          {(id) => (
            <textarea
              id={id}
              className="min-h-56 w-full rounded-xl border border-line bg-surface p-2 font-mono text-xs"
              value={f.rules ?? ''}
              maxLength={initial.rules_max_chars}
              onChange={(e) => set({ rules: e.target.value })}
            />
          )}
        </Field>
        {initial.rules_is_draft ? (
          <p role="note" className="m-0 text-sm text-warn" data-testid="rules-draft">
            {t('card.draft')}
          </p>
        ) : null}
        {!initial.rules_fit && f.size === 'CR80' ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {t('card.tooLong')}
          </p>
        ) : null}
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" disabled={preview.isPending} onClick={() => void refresh()}>
            {t('card.refresh')}
          </Button>
          <Can perm="settings.card_manage">
            <Button
              disabled={save.isPending}
              onClick={() =>
                save
                  .mutateAsync(f)
                  .then(() => toast.success(t('card.saved')))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('card.save')}
            </Button>
          </Can>
        </div>
      </section>
      <section
        className="rounded-2xl border border-line bg-surface p-2"
        aria-label={t('card.preview')}
      >
        {url ? (
          <iframe title={t('card.preview')} src={url} className="h-[36rem] w-full rounded-xl" />
        ) : (
          <LoadingState />
        )}
      </section>
    </div>
  )
}

/** Settings → Documents → Registration card: colour, size, dates and the rules text. */
export default function CardSettingsPage() {
  const { t } = useTranslation('settings')
  const q = useCardSettings()
  return (
    <div className="grid gap-4">
      <PageHeader title={t('card.title')} subtitle={t('card.subtitle')} />
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError || !q.data ? (
        <ErrorState onRetry={() => void q.refetch()} />
      ) : (
        <Form key={q.dataUpdatedAt} initial={q.data} />
      )}
    </div>
  )
}
