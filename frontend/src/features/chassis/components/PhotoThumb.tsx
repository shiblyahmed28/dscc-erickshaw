import { useFileUrl } from '@/shared/files/useFileUrl'

/** A stored picture as a small image (short-lived signed link, fetched when shown). */
export function PhotoThumb({
  fileId,
  alt,
  className = 'h-32 w-full rounded-md object-cover',
}: {
  fileId: string
  alt: string
  className?: string
}) {
  const link = useFileUrl(fileId)
  return link.data ? (
    <img src={link.data.url} alt={alt} className={className} loading="lazy" />
  ) : (
    <div className={`${className} animate-pulse bg-soft`} aria-hidden />
  )
}
