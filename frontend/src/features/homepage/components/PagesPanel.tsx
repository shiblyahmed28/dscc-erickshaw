import { useState } from 'react'
import { Plus } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useLang } from '@/shared/i18n/useLang'
import { Button } from '@/shared/components/ui/button'
import { cn } from '@/shared/utils/cn'
import { useCreatePage, useReorderPages, useUpdatePage } from '../api/homepageApi'
import type { Overview } from '../types'
import { PageEditor } from './PageEditor'
import { SelectField, SortableList, TextField } from './fields'

/** The page list (drag or arrows to reorder, show or hide) and the editor of the chosen page. */
export function PagesPanel({ overview }: { overview: Overview }) {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const lang = useLang()
  const titleOf = (p: { title_bn: string; title_en: string }) =>
    lang === 'bn' ? p.title_bn || p.title_en : p.title_en || p.title_bn
  const reorder = useReorderPages()
  const create = useCreatePage()
  const update = useUpdatePage()
  const [chosen, setChosen] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [form, setForm] = useState({ slug: '', title_bn: '', title_en: '', kind: 'PAGE' })
  const page = overview.pages.find((p) => p.id === chosen) ?? overview.pages[0]
  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <div className="grid content-start gap-3">
        <SortableList
          label={t('pages.list')}
          items={overview.pages}
          onMove={(ids) => reorder.mutate(ids, { onError: (e) => toast.error(apiError(e)) })}
          render={(p) => (
            <div className="flex items-center gap-2 pr-1">
              <button
                type="button"
                onClick={() => setChosen(p.id)}
                aria-current={page?.id === p.id}
                className={cn(
                  'min-h-11 min-w-0 flex-1 rounded-md px-2 text-left text-sm',
                  page?.id === p.id ? 'bg-soft font-semibold' : 'hover:bg-soft',
                )}
              >
                <span className="block truncate">{titleOf(p)}</span>
                <span className="block truncate text-xs text-muted">
                  {p.slug} · {t(`kind.${p.kind}`)}
                </span>
              </button>
              {p.kind === 'HOME' ? null : (
                <label className="flex items-center gap-1 text-xs">
                  <input
                    type="checkbox"
                    checked={p.is_visible}
                    aria-label={t('pages.showHide', { title: titleOf(p) })}
                    onChange={(e) =>
                      update.mutate(
                        { id: p.id, values: { is_visible: e.target.checked } },
                        { onError: (err) => toast.error(apiError(err)) },
                      )
                    }
                  />
                </label>
              )}
            </div>
          )}
        />
        {adding ? (
          <form
            className="grid gap-2 rounded-lg border border-line p-3"
            onSubmit={(e) => {
              e.preventDefault()
              create.mutate(form as never, {
                onSuccess: (p) => {
                  toast.success(t('pages.created'))
                  setAdding(false)
                  setChosen(p.id)
                  setForm({ slug: '', title_bn: '', title_en: '', kind: 'PAGE' })
                },
                onError: (err) => toast.error(apiError(err)),
              })
            }}
          >
            <TextField
              label={t('page.slug')}
              value={form.slug}
              onChange={(v) => setForm({ ...form, slug: v })}
            />
            <TextField
              label={`${t('field.title')} (বাংলা)`}
              value={form.title_bn}
              onChange={(v) => setForm({ ...form, title_bn: v })}
            />
            <TextField
              label={`${t('field.title')} (English)`}
              value={form.title_en}
              onChange={(v) => setForm({ ...form, title_en: v })}
            />
            <SelectField
              label={t('pages.kind')}
              value={form.kind}
              options={[
                { value: 'PAGE', label: t('kind.PAGE') },
                { value: 'SERVICE', label: t('kind.SERVICE') },
              ]}
              onChange={(v) => setForm({ ...form, kind: v })}
            />
            <div className="flex gap-2">
              <Button type="submit" disabled={create.isPending}>
                {t('pages.create')}
              </Button>
              <Button type="button" variant="outline" onClick={() => setAdding(false)}>
                {t('cancel')}
              </Button>
            </div>
          </form>
        ) : (
          <Button type="button" variant="outline" onClick={() => setAdding(true)}>
            <Plus /> {t('pages.add')}
          </Button>
        )}
      </div>
      {page ? (
        <PageEditor
          key={page.id}
          page={page}
          options={overview.options}
          media={overview.media}
          onRemoved={() => setChosen(null)}
        />
      ) : null}
    </div>
  )
}
