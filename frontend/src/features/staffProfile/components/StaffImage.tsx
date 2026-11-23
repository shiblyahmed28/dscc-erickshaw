import { useFileUrl } from '@/shared/files/useFileUrl'
import { cn } from '@/shared/utils/cn'

/** A staff photo or signature from the private bucket (short-lived signed link). */
export function StaffImage({
  fileId,
  alt,
  className,
  empty,
}: {
  fileId: string | null
  alt: string
  className?: string
  empty: string
}) {
  const url = useFileUrl(fileId ?? undefined)
  if (!fileId || !url.data)
    return (
      <span
        className={cn(
          'grid place-items-center rounded-lg border border-dashed border-line text-xs text-muted',
          className,
        )}
      >
        {fileId ? '…' : empty}
      </span>
    )
  return <img src={url.data.url} alt={alt} className={cn('rounded-lg object-contain', className)} />
}
