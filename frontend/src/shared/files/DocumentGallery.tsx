import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { FileText } from 'lucide-react'
import { cn } from '@/shared/utils/cn'
import { DocumentViewer, type ViewerItem } from './DocumentViewer'
import { useInlineFile } from './useInlineFile'

function Thumb({ item, onOpen }: { item: ViewerItem; onOpen: () => void }) {
  const { t } = useTranslation('files')
  const file = useInlineFile(item.fileId)
  const image = file.data?.mime_type.startsWith('image/')
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`${t('viewer.view')}: ${item.label}`}
      className="grid min-h-11 gap-1 rounded-xl border border-line bg-surface p-2 text-start hover:bg-soft"
    >
      {image && file.data ? (
        <img src={file.data.url} alt="" className="h-28 w-full rounded-md object-cover" />
      ) : (
        <span
          aria-hidden
          className={cn(
            'grid h-28 w-full place-items-center rounded-md bg-soft text-muted',
            file.isLoading && 'animate-pulse',
          )}
        >
          <FileText className="size-8" />
        </span>
      )}
      <span className="truncate text-sm font-medium">{item.label}</span>
    </button>
  )
}

/** Thumbnails that open the inline viewer, with next/previous across the whole list. */
export function DocumentGallery({ items, empty }: { items: ViewerItem[]; empty?: string }) {
  const [open, setOpen] = useState<number | null>(null)
  if (items.length === 0) return empty ? <p className="m-0 text-sm text-muted">{empty}</p> : null
  return (
    <>
      <ul className="m-0 grid list-none gap-2 p-0 sm:grid-cols-3 lg:grid-cols-4">
        {items.map((it, i) => (
          <li key={`${it.fileId}-${i}`}>
            <Thumb item={it} onOpen={() => setOpen(i)} />
          </li>
        ))}
      </ul>
      <DocumentViewer items={items} index={open} onIndex={setOpen} />
    </>
  )
}
