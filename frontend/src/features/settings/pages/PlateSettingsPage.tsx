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
  type PlateLayout,
  type PlateLayoutInput,
  usePlateLayout,
  usePlatePreview,
  useSavePlateLayout,
} from '../api/settingsApi'

function toBlobUrl(base64: string): string {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))
  return URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' }))
}

function Form({ initial }: { initial: PlateLayout }) {
  const { t } = useTranslation('settings')
  const apiError = useApiError()
  const save = useSavePlateLayout()
  const preview = usePlatePreview()
  const [f, setF] = useState<PlateLayoutInput>({
    background: initial.background,
    size: initial.size,
    custom_width_mm: initial.custom_width_mm,
    custom_height_mm: initial.custom_height_mm,
    vehicle_label: initial.vehicle_label,
    show_dates: initial.show_dates,
  })
  const [url, setUrl] = useState<string | null>(null)
  const set = (patch: PlateLayoutInput) => setF((x) => ({ ...x, ...patch }))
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
          label={t('plate.background')}
          type="color"
          value={f.background ?? '#F7D417'}
          onChange={(e) => set({ background: e.target.value.toUpperCase() })}
        />
        <Field label={t('plate.size')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={f.size}
              onChange={(e) => set({ size: e.target.value as PlateLayout['size'] })}
            >
              <option value="A5">{t('plate.sizes.A5')}</option>
              <option value="A4">{t('plate.sizes.A4')}</option>
              <option value="CUSTOM">{t('plate.sizes.CUSTOM')}</option>
            </select>
          )}
        </Field>
        {f.size === 'CUSTOM' ? (
          <div className="grid grid-cols-2 gap-3">
            <TextField
              label={t('plate.width')}
              type="number"
              value={f.custom_width_mm}
              onChange={(e) => set({ custom_width_mm: Number(e.target.value) })}
            />
            <TextField
              label={t('plate.height')}
              type="number"
              value={f.custom_height_mm}
              onChange={(e) => set({ custom_height_mm: Number(e.target.value) })}
            />
          </div>
        ) : null}
        <TextField
          label={t('plate.label')}
          value={f.vehicle_label}
          onChange={(e) => set({ vehicle_label: e.target.value })}
        />
        <fieldset className="m-0 grid gap-1 border-0 p-0">
          <legend className="text-sm font-medium">{t('plate.dates')}</legend>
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
              {t(`plate.date.${k}`)}
            </label>
          ))}
        </fieldset>
        <p className="m-0 text-sm text-muted">{t('plate.note')}</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" disabled={preview.isPending} onClick={() => void refresh()}>
            {t('plate.refresh')}
          </Button>
          <Can perm="settings.plate_manage">
            <Button
              disabled={save.isPending}
              onClick={() =>
                save
                  .mutateAsync(f)
                  .then(() => toast.success(t('plate.saved')))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('plate.save')}
            </Button>
          </Can>
        </div>
      </section>
      <section
        className="rounded-2xl border border-line bg-surface p-2"
        aria-label={t('plate.preview')}
      >
        {url ? (
          <iframe title={t('plate.preview')} src={url} className="h-[28rem] w-full rounded-xl" />
        ) : (
          <LoadingState />
        )}
      </section>
    </div>
  )
}

/** Settings → Documents → Plate: colour, size, label and dates, with a live PDF preview. */
export default function PlateSettingsPage() {
  const { t } = useTranslation('settings')
  const q = usePlateLayout()
  return (
    <div className="grid gap-4">
      <PageHeader title={t('plate.title')} subtitle={t('plate.subtitle')} />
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
