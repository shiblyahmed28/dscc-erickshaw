import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useLang } from '@/shared/i18n/useLang'
import { Button } from '@/shared/components/ui/button'
import { todayInDhaka } from '@/shared/i18n/today'
import {
  useCreateNotice,
  useDeleteNotice,
  useUpdateNotice,
  type NoticeInput,
} from '../api/homepageApi'
import type { HomeNotice, Overview } from '../types'
import { BiField, Check, SelectField, TextField } from './fields'

const blank = (): NoticeInput => ({
  on_date: todayInDhaka(),
  title_bn: '',
  title_en: '',
  media_id: null,
  publish_from: null,
  publish_until: null,
  is_visible: true,
  is_new: false,
})

/** Notices: date, title in both languages, an optional PDF and a publish window. */
export function NoticesPanel({ overview }: { overview: Overview }) {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const create = useCreateNotice()
  const [form, setForm] = useState<NoticeInput>(blank())
  const pdfs = overview.media.filter((m) => m.kind === 'DOCUMENT')
  return (
    <div className="grid gap-4">
      <form
        className="grid gap-3 rounded-lg border border-line p-4"
        onSubmit={(e) => {
          e.preventDefault()
          create.mutate(form, {
            onSuccess: () => {
              toast.success(t('notice.created'))
              setForm(blank())
            },
            onError: (err) => toast.error(apiError(err)),
          })
        }}
      >
        <h3 className="m-0 text-base font-semibold">{t('notice.add')}</h3>
        <NoticeFields value={form} onChange={setForm} pdfs={pdfs} />
        <div>
          <Button type="submit" disabled={create.isPending}>
            {t('notice.addButton')}
          </Button>
        </div>
      </form>
      <ul className="m-0 grid list-none gap-3 p-0">
        {overview.notices.map((n) => (
          <NoticeRow key={n.id} notice={n} pdfs={pdfs} />
        ))}
      </ul>
      {overview.notices.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('notice.none')}</p>
      ) : null}
    </div>
  )
}

function NoticeFields({
  value,
  onChange,
  pdfs,
}: {
  value: NoticeInput
  onChange: (v: NoticeInput) => void
  pdfs: Overview['media']
}) {
  const { t } = useTranslation('homepage')
  return (
    <>
      <TextField
        label={t('notice.date')}
        type="date"
        value={value.on_date ?? ''}
        onChange={(v) => onChange({ ...value, on_date: v })}
      />
      <BiField
        label={t('field.title')}
        data={value as Record<string, unknown>}
        name="title"
        onChange={(k, v) => onChange({ ...value, [k]: v })}
      />
      <SelectField
        label={t('notice.pdf')}
        value={value.media_id ?? ''}
        options={[
          { value: '', label: t('notice.noPdf') },
          ...pdfs.map((m) => ({ value: m.id, label: m.title })),
        ]}
        onChange={(v) => onChange({ ...value, media_id: v || null })}
      />
      <div className="grid gap-3 md:grid-cols-2">
        <TextField
          label={t('notice.from')}
          type="date"
          value={value.publish_from ?? ''}
          onChange={(v) => onChange({ ...value, publish_from: v || null })}
        />
        <TextField
          label={t('notice.until')}
          type="date"
          value={value.publish_until ?? ''}
          onChange={(v) => onChange({ ...value, publish_until: v || null })}
        />
      </div>
      <Check
        label={t('notice.visible')}
        checked={value.is_visible ?? true}
        onChange={(v) => onChange({ ...value, is_visible: v })}
      />
      <Check
        label={t('notice.isNew')}
        checked={value.is_new ?? false}
        onChange={(v) => onChange({ ...value, is_new: v })}
      />
    </>
  )
}

function NoticeRow({ notice, pdfs }: { notice: HomeNotice; pdfs: Overview['media'] }) {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const lang = useLang()
  const update = useUpdateNotice()
  const remove = useDeleteNotice()
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState<NoticeInput>({ ...notice })
  return (
    <li className="grid gap-2 rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-muted">{notice.on_date}</span>
        <span className="min-w-0 flex-1 truncate text-sm font-medium">
          {lang === 'bn' ? notice.title_bn || notice.title_en : notice.title_en || notice.title_bn}
        </span>
        {!notice.is_visible ? (
          <span className="rounded bg-soft px-2 py-0.5 text-xs">{t('hidden')}</span>
        ) : null}
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          {t('notice.edit')}
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() =>
            remove.mutate(notice.id, {
              onSuccess: () => toast.success(t('notice.deleted')),
              onError: (e) => toast.error(apiError(e)),
            })
          }
        >
          {t('notice.delete')}
        </Button>
      </div>
      {open ? (
        <div className="grid gap-3 border-t border-line pt-3">
          <NoticeFields value={form} onChange={setForm} pdfs={pdfs} />
          <div>
            <Button
              type="button"
              disabled={update.isPending}
              onClick={() =>
                update.mutate(
                  { id: notice.id, values: form },
                  {
                    onSuccess: () => toast.success(t('notice.saved')),
                    onError: (e) => toast.error(apiError(e)),
                  },
                )
              }
            >
              {t('notice.save')}
            </Button>
          </div>
        </div>
      ) : null}
    </li>
  )
}
