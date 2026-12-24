import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useLang } from '@/shared/i18n/useLang'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import {
  useAddBlock,
  useDeletePage,
  useReorderBlocks,
  useUpdatePage,
  type PageInput,
} from '../api/homepageApi'
import type { BlockType, HomeMedia, HomePage, Options } from '../types'
import { BlockCard } from './BlockCard'
import { BiField, Check, SelectField, SortableList, TextField } from './fields'

/** The selected page: its own fields, then its blocks (drag or arrows to reorder). */
export function PageEditor({
  page,
  options,
  media,
  onRemoved,
}: {
  page: HomePage
  options: Options
  media: HomeMedia[]
  onRemoved: () => void
}) {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const lang = useLang()
  const update = useUpdatePage()
  const remove = useDeletePage()
  const add = useAddBlock()
  const reorder = useReorderBlocks()
  const [values, setValues] = useState<PageInput>({})
  const [confirm, setConfirm] = useState(false)
  const [newType, setNewType] = useState<BlockType>('TEXT')
  const current = { ...page, ...values }
  const dirty = Object.keys(values).length > 0
  const set = (key: string, value: unknown) => setValues((v) => ({ ...v, [key]: value }))
  const home = page.kind === 'HOME'
  return (
    <div className="grid gap-4">
      <section
        className="grid gap-3 rounded-lg border border-line p-4"
        aria-label={t('page.fields')}
      >
        <h3 className="m-0 text-base font-semibold">{t('page.fields')}</h3>
        <BiField label={t('field.title')} data={current} name="title" onChange={set} />
        <BiField label={t('field.summary')} data={current} name="summary" onChange={set} />
        <div className="grid gap-3 md:grid-cols-3">
          {home ? null : (
            <TextField
              label={t('page.slug')}
              value={current.slug}
              onChange={(v) => set('slug', v)}
            />
          )}
          <SelectField
            label={t('page.colour')}
            value={current.colour}
            options={options.colours.map((c) => ({ value: c, label: t(`colour.${c}`) }))}
            onChange={(v) => set('colour', v)}
          />
          <SelectField
            label={t('page.icon')}
            value={current.icon}
            options={options.icons.map((c) => ({ value: c, label: t(`icon.${c}`) }))}
            onChange={(v) => set('icon', v)}
          />
          <SelectField
            label={t('page.menu')}
            value={current.menu}
            options={options.menus.map((m) => ({ value: m, label: t(`menu.${m}`) }))}
            onChange={(v) => set('menu', v)}
          />
          <TextField
            label={t('page.applyPath')}
            value={current.apply_path}
            onChange={(v) => set('apply_path', v)}
          />
        </div>
        {home ? null : (
          <Check
            label={t('page.visible')}
            checked={current.is_visible}
            onChange={(v) => set('is_visible', v)}
          />
        )}
        <div className="flex gap-2">
          <Button
            type="button"
            disabled={!dirty || update.isPending}
            onClick={() =>
              update.mutate(
                { id: page.id, values },
                {
                  onSuccess: () => {
                    setValues({})
                    toast.success(t('page.saved'))
                  },
                  onError: (e) => toast.error(apiError(e)),
                },
              )
            }
          >
            {t('page.save')}
          </Button>
          {home ? null : (
            <Button type="button" variant="outline" onClick={() => setConfirm(true)}>
              {t('page.delete')}
            </Button>
          )}
        </div>
      </section>

      <section className="grid gap-3" aria-label={t('page.blocks')}>
        <h3 className="m-0 text-base font-semibold">{t('page.blocks')}</h3>
        {page.blocks.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('page.noBlocks')}</p>
        ) : null}
        <SortableList
          label={t('page.blocks')}
          items={page.blocks}
          onMove={(ids) =>
            reorder.mutate({ page: page.id, ids }, { onError: (e) => toast.error(apiError(e)) })
          }
          render={(b) => <BlockCard block={b} options={options} media={media} />}
        />
        <div className="flex flex-wrap items-end gap-2">
          <SelectField
            label={t('page.addBlock')}
            value={newType}
            options={options.block_types.map((b) => ({ value: b, label: t(`block.${b}`) }))}
            onChange={(v) => setNewType(v as BlockType)}
          />
          <Button
            type="button"
            variant="outline"
            disabled={add.isPending}
            onClick={() =>
              add.mutate(
                { page: page.id, type: newType, data: {} },
                {
                  onSuccess: () => toast.success(t('block.added')),
                  onError: (e) => toast.error(apiError(e)),
                },
              )
            }
          >
            {t('page.addBlockButton')}
          </Button>
        </div>
      </section>

      <ConfirmDialog
        open={confirm}
        title={t('page.deleteTitle', {
          title: lang === 'bn' ? page.title_bn || page.title_en : page.title_en || page.title_bn,
        })}
        description={t('page.deleteText')}
        destructive
        onCancel={() => setConfirm(false)}
        onConfirm={() => {
          setConfirm(false)
          remove.mutate(page.id, {
            onSuccess: () => {
              toast.success(t('page.deleted'))
              onRemoved()
            },
            onError: (e) => toast.error(apiError(e)),
          })
        }}
      />
    </div>
  )
}
