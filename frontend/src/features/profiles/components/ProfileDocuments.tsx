import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { DocumentGallery } from '@/shared/files/DocumentGallery'
import { DocumentViewer } from '@/shared/files/DocumentViewer'
import { useInlineFile } from '@/shared/files/useInlineFile'
import type { ViewerItem } from '@/shared/files/DocumentViewer'
import { cn } from '@/shared/utils/cn'

export interface ProfileDoc {
  file: string
  kind: string
  application_no: string
  origin: string
}

/** Item label: "Photo · APP-2026-000007" (document type, then the application it came from). */
function useDocItems(docs: ProfileDoc[], only?: (d: ProfileDoc) => boolean): ViewerItem[] {
  const { t } = useTranslation('applications')
  return docs
    .filter((d) => (only ? only(d) : true))
    .map((d) => ({
      fileId: d.file,
      label: `${t(`docType.${d.kind}`, { defaultValue: d.kind })}${d.application_no ? ` · ${d.application_no}` : ''}`,
    }))
}

/** Every uploaded document and photo, viewable inline by any staff member in any zone (R-D40). */
export function ProfileDocuments({ docs }: { docs: ProfileDoc[] }) {
  const { t } = useTranslation('files')
  return <DocumentGallery items={useDocItems(docs)} empty={t('viewer.noDocuments')} />
}

/** The photo in a profile header: the owner's application photo (the one printed on the card),
 * else the person's own; opens in the viewer. */
export function ProfilePhoto({
  fileId,
  label,
  className,
}: {
  fileId: string | null | undefined
  label: string
  className?: string
}) {
  const file = useInlineFile(fileId)
  const [open, setOpen] = useState<number | null>(null)
  if (!fileId) return null
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(0)}
        aria-label={label}
        className={cn(
          'size-24 shrink-0 overflow-hidden rounded-xl border border-line bg-soft',
          className,
        )}
      >
        {file.data ? (
          <img src={file.data.url} alt={label} className="size-full object-cover" />
        ) : null}
      </button>
      <DocumentViewer items={[{ fileId, label }]} index={open} onIndex={setOpen} />
    </>
  )
}
