import { useState } from 'react'
import { ChevronDown, ChevronRight, Eye, EyeOff, Trash2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useLang } from '@/shared/i18n/useLang'
import { Button } from '@/shared/components/ui/button'
import { useDeleteBlock, useUpdateBlock } from '../api/homepageApi'
import type { BlockData, HomeBlock, HomeMedia, Options } from '../types'
import { BlockForm } from './BlockForm'
import { str } from '../lib'

/** One block in a page: its type, a visibility switch, and its form when opened. */
export function BlockCard({
  block,
  options,
  media,
}: {
  block: HomeBlock
  options: Options
  media: HomeMedia[]
}) {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const lang = useLang()
  const update = useUpdateBlock()
  const remove = useDeleteBlock()
  const [open, setOpen] = useState(false)
  const [data, setData] = useState<BlockData>(block.data)
  const changed = JSON.stringify(data) !== JSON.stringify(block.data)
  const summary =
    [lang, lang === 'bn' ? 'en' : 'bn']
      .flatMap((l) => ['title', 'heading', 'label'].map((k) => str(block.data, `${k}_${l}`)))
      .find(Boolean) ?? ''
  return (
    <div className="grid gap-2 px-1">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? <ChevronDown /> : <ChevronRight />}
          <span className="font-semibold">{t(`block.${block.type}`)}</span>
        </Button>
        {summary ? <span className="truncate text-sm text-muted">{summary}</span> : null}
        {!block.is_visible ? (
          <span className="rounded bg-soft px-2 py-0.5 text-xs">{t('hidden')}</span>
        ) : null}
        <span className="ml-auto flex gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={block.is_visible ? t('block.hide') : t('block.show')}
            onClick={() =>
              update.mutate(
                { id: block.id, is_visible: !block.is_visible },
                { onError: (e) => toast.error(apiError(e)) },
              )
            }
          >
            {block.is_visible ? <Eye /> : <EyeOff />}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={t('block.delete')}
            onClick={() =>
              remove.mutate(block.id, {
                onSuccess: () => toast.success(t('block.deleted')),
                onError: (e) => toast.error(apiError(e)),
              })
            }
          >
            <Trash2 />
          </Button>
        </span>
      </div>
      {open ? (
        <div className="grid gap-3 border-t border-line pt-3">
          <BlockForm
            type={block.type}
            data={data}
            onChange={setData}
            options={options}
            media={media}
          />
          <div className="flex gap-2">
            <Button
              type="button"
              disabled={!changed || update.isPending}
              onClick={() =>
                update.mutate(
                  { id: block.id, data },
                  {
                    onSuccess: () => toast.success(t('block.saved')),
                    onError: (e) => toast.error(apiError(e)),
                  },
                )
              }
            >
              {t('block.save')}
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={!changed}
              onClick={() => setData(block.data)}
            >
              {t('block.revert')}
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  )
}
