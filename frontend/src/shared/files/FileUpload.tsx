import { useId, useRef, useState, type DragEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Paperclip } from 'lucide-react'
import { Button } from '@/shared/components/ui/button'
import { useApiError } from '@/shared/api/useApiError'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { uploadFile, type UploadedFile } from './upload'
import {
  acceptFor,
  checkFile,
  maxKbFor,
  shortHash,
  type FilePurpose,
  type FileProblem,
} from './validation'

interface Props {
  purpose: FilePurpose
  onUploaded?: (file: UploadedFile) => void
  disabled?: boolean
  className?: string
  /** Upload address when it is not the staff one. */
  endpoint?: string
}

type State =
  | { kind: 'idle' }
  | { kind: 'rejected'; problem: FileProblem }
  | { kind: 'uploading'; name: string; progress: number }
  | { kind: 'done'; file: UploadedFile }
  | { kind: 'failed'; message: string }

/**
 * Drag-and-drop file field: checks type and size in the browser (mirroring the server), shows upload
 * progress, and on success the short SHA-256 of the stored file. The server stays the authority.
 */
export function FileUpload({ purpose, onUploaded, disabled, className, endpoint }: Props) {
  const { t } = useTranslation('files')
  const lang = useLang()
  const apiError = useApiError()
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [state, setState] = useState<State>({ kind: 'idle' })
  const [dragging, setDragging] = useState(false)
  const busy = state.kind === 'uploading'
  const kb = maxKbFor(purpose)
  const max =
    kb < 1024
      ? t('size.kb', { n: formatNumber(kb, lang) })
      : t('size.mb', { n: formatNumber(kb / 1024, lang) })

  const start = async (file: File) => {
    const problem = checkFile(file, purpose)
    if (problem) {
      setState({ kind: 'rejected', problem })
      return
    }
    setState({ kind: 'uploading', name: file.name, progress: 0 })
    try {
      const uploaded = await uploadFile({
        file,
        purpose,
        endpoint,
        onProgress: (progress) => setState({ kind: 'uploading', name: file.name, progress }),
      })
      setState({ kind: 'done', file: uploaded })
      onUploaded?.(uploaded)
    } catch (e) {
      setState({ kind: 'failed', message: apiError(e) })
    }
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file && !disabled && !busy) void start(file)
  }

  const reset = () => {
    setState({ kind: 'idle' })
    if (inputRef.current) inputRef.current.value = ''
  }

  return (
    <div className={cn('grid gap-2', className)}>
      <label
        htmlFor={inputId}
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={cn(
          'flex min-h-28 cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border-2 border-dashed border-line bg-surface p-4 text-center',
          dragging && 'border-brand bg-soft',
          (disabled || busy) && 'cursor-not-allowed opacity-60',
        )}
      >
        <Paperclip aria-hidden className="size-6 text-muted" />
        <span className="font-semibold">{t('upload.drop')}</span>
        <span className="text-[12.5px] text-muted">
          {t('upload.hint', {
            types: acceptFor(purpose).replaceAll('.', '').replaceAll(',', ', ').toUpperCase(),
            max,
          })}
        </span>
        <input
          id={inputId}
          ref={inputRef}
          type="file"
          className="sr-only"
          accept={acceptFor(purpose)}
          disabled={disabled || busy}
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) void start(file)
          }}
        />
      </label>

      {state.kind === 'rejected' ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {t(`problem.${state.problem}`, { max })}
        </p>
      ) : null}

      {state.kind === 'uploading' ? (
        <div className="grid gap-1" role="status" aria-live="polite">
          <span className="text-sm">
            {t('upload.uploading', {
              percent: `${formatNumber(Math.round(state.progress * 100), lang)}%`,
            })}{' '}
            <span className="text-muted">{state.name}</span>
          </span>
          <progress
            max={100}
            value={Math.round(state.progress * 100)}
            aria-label={state.name}
            className="h-2 w-full accent-brand"
          />
        </div>
      ) : null}

      {state.kind === 'done' ? (
        <div role="status" className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
          <span className="font-semibold text-good">{t('upload.done')}</span>
          <span>{state.file.original_name}</span>
          <span className="text-muted">
            {t('upload.hash', { hash: shortHash(state.file.sha256) })}
          </span>
          <Button type="button" variant="ghost" size="sm" onClick={reset}>
            {t('upload.remove')}
          </Button>
        </div>
      ) : null}

      {state.kind === 'failed' ? (
        <div role="alert" className="flex flex-wrap items-center gap-x-3 text-sm text-bad">
          <span>
            {t('upload.failed')}: {state.message}
          </span>
          <Button type="button" variant="ghost" size="sm" onClick={reset}>
            {t('upload.remove')}
          </Button>
        </div>
      ) : null}
    </div>
  )
}
