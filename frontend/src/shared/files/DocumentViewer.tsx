import { useState, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Maximize,
  RotateCw,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useInlineFile } from './useInlineFile'

export interface ViewerItem {
  fileId: string
  /** What it is (document type, photo view), already translated. */
  label: string
}

interface Props {
  items: ViewerItem[]
  /** Index of the open item, or null when closed. */
  index: number | null
  onIndex: (i: number | null) => void
}

const MIN = 0.5
const MAX = 4

/** Shows one uploaded document or photo inside the app (R2.3): images zoom, rotate and fit; PDFs
 * open in the browser's viewer; anything else offers a link. Left/right arrows move between the
 * files, `+` `-` zoom, `r` rotates, Esc closes. The file comes from a 5-minute signed link. */
export function DocumentViewer({ items, index, onIndex }: Props) {
  const item = index === null ? null : (items[index] ?? null)
  if (item === null || index === null) return null
  // keyed by the file, so zoom and rotation start fresh for each file
  return <ViewerBody key={item.fileId} items={items} index={index} onIndex={onIndex} />
}

function ViewerBody({ items, index, onIndex }: Props & { index: number }) {
  const { t } = useTranslation('files')
  const lang = useLang()
  const item = items[index] as ViewerItem
  const file = useInlineFile(item.fileId)
  const [zoom, setZoom] = useState(1)
  const [turn, setTurn] = useState(0)

  const go = (step: number) => onIndex((index + step + items.length) % items.length)
  const onKey = (e: KeyboardEvent) => {
    if (e.key === 'ArrowRight') go(1)
    else if (e.key === 'ArrowLeft') go(-1)
    else if (e.key === '+' || e.key === '=') setZoom((z) => Math.min(MAX, z + 0.25))
    else if (e.key === '-') setZoom((z) => Math.max(MIN, z - 0.25))
    else if (e.key.toLowerCase() === 'r') setTurn((d) => (d + 90) % 360)
  }
  const mime = file.data?.mime_type ?? ''
  const isImage = mime.startsWith('image/')
  const isPdf = mime === 'application/pdf'

  return (
    <Dialog open onOpenChange={(o) => !o && onIndex(null)}>
      <DialogContent
        className="grid h-[92vh] max-h-[92vh] w-[96vw] max-w-5xl grid-rows-[auto_auto_1fr] gap-2 p-3 sm:p-4"
        onKeyDown={onKey}
        aria-label={t('viewer.title')}
      >
        <DialogHeader>
          <DialogTitle className="truncate text-base">{item.label}</DialogTitle>
          <DialogDescription className="text-xs">
            {t('viewer.position', {
              n: formatNumber(index + 1, lang),
              total: formatNumber(items.length, lang),
            })}
            {file.data?.name ? ` · ${file.data.name}` : ''}
          </DialogDescription>
        </DialogHeader>
        <div
          className="flex flex-wrap items-center gap-1"
          role="toolbar"
          aria-label={t('viewer.tools')}
        >
          <Button
            variant="outline"
            size="sm"
            className="min-h-11"
            onClick={() => go(-1)}
            disabled={items.length < 2}
            aria-label={t('viewer.previous')}
          >
            <ChevronLeft aria-hidden />
          </Button>
          <Button
            variant="outline"
            size="sm"
            className="min-h-11"
            onClick={() => go(1)}
            disabled={items.length < 2}
            aria-label={t('viewer.next')}
          >
            <ChevronRight aria-hidden />
          </Button>
          {isImage ? (
            <>
              <Button
                variant="outline"
                size="sm"
                className="min-h-11"
                onClick={() => setZoom((z) => Math.min(MAX, z + 0.25))}
                aria-label={t('viewer.zoomIn')}
              >
                <ZoomIn aria-hidden />
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="min-h-11"
                onClick={() => setZoom((z) => Math.max(MIN, z - 0.25))}
                aria-label={t('viewer.zoomOut')}
              >
                <ZoomOut aria-hidden />
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="min-h-11"
                onClick={() => {
                  setZoom(1)
                  setTurn(0)
                }}
                aria-label={t('viewer.fit')}
              >
                <Maximize aria-hidden />
              </Button>
              <Button
                variant="outline"
                size="sm"
                className="min-h-11"
                onClick={() => setTurn((d) => (d + 90) % 360)}
                aria-label={t('viewer.rotate')}
              >
                <RotateCw aria-hidden />
              </Button>
            </>
          ) : null}
          {file.data ? (
            <Button asChild variant="outline" size="sm" className="ms-auto min-h-11">
              <a href={file.data.url} target="_blank" rel="noreferrer">
                <ExternalLink aria-hidden /> {t('viewer.open')}
              </a>
            </Button>
          ) : null}
        </div>
        <div
          className="min-h-0 overflow-auto rounded-lg border border-line bg-soft"
          data-testid="viewer-body"
        >
          {file.isLoading ? (
            <p className="m-0 grid h-full place-items-center text-muted">{t('viewer.loading')}</p>
          ) : file.isError || !file.data ? (
            <p role="alert" className="m-0 grid h-full place-items-center text-bad">
              {t('viewer.failed')}
            </p>
          ) : isImage ? (
            <div className="grid min-h-full place-items-center p-2">
              <img
                src={file.data.url}
                alt={item.label}
                draggable={false}
                style={{
                  transform: `rotate(${turn}deg) scale(${zoom})`,
                  transition: 'transform 0.15s',
                }}
                className="max-h-[70vh] max-w-full object-contain"
              />
            </div>
          ) : isPdf ? (
            <iframe
              src={file.data.url}
              title={item.label}
              className="h-full min-h-[60vh] w-full border-0"
            />
          ) : (
            <p className="m-0 grid h-full place-items-center p-4 text-center text-muted">
              {t('viewer.unsupported')}
            </p>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
