import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Eye } from 'lucide-react'
import { Button } from '@/shared/components/ui/button'
import { DocumentViewer, type ViewerItem } from '@/shared/files/DocumentViewer'
import type { ApplicationDocument } from '../types'

const docLabel = (
  t: (k: string) => string,
  d: Pick<ApplicationDocument, 'doc_type' | 'subtype'>,
): string => {
  // a few documents are told apart by their subtype
  const named = ['SIGNED_FORM', 'NAME_PROOF', 'SIGNATURE'].includes(d.subtype)
  return t(`docType.${named ? d.subtype : d.doc_type}`)
}

/** An application's documents; each one with a file opens in the inline viewer (R2.3), with
 * next/previous across all of them. ``extra`` adds per-row controls (the reviewer's verify). */
export function DocumentList({
  documents,
  extra,
}: {
  documents: ApplicationDocument[]
  extra?: (d: ApplicationDocument) => ReactNode
}) {
  const { t } = useTranslation('applications')
  const { t: tf } = useTranslation('files')
  const [open, setOpen] = useState<number | null>(null)
  const viewable = documents.filter((d) => d.file)
  const items: ViewerItem[] = viewable.map((d) => ({
    fileId: d.file as string,
    label: `${docLabel(t, d)}${d.reference ? ` · ${d.reference}` : ''}`,
  }))
  return (
    <>
      <ul data-slot="doc-list" className="m-0 grid list-none gap-2 p-0">
        {documents.map((d) => {
          const at = viewable.findIndex((v) => v.id === d.id)
          return (
            <li
              key={d.id}
              data-slot="doc"
              data-status={d.status}
              className="flex flex-wrap items-center gap-2"
            >
              <span>
                {docLabel(t, d)}
                {d.reference ? ` · ${d.reference}` : ''}
                {d.original_name ? ` · ${d.original_name}` : ''}
              </span>
              {at >= 0 ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setOpen(at)}
                  aria-label={`${tf('viewer.view')}: ${docLabel(t, d)}`}
                >
                  <Eye aria-hidden /> {tf('viewer.view')}
                </Button>
              ) : null}
              {extra?.(d)}
            </li>
          )
        })}
      </ul>
      <DocumentViewer items={items} index={open} onIndex={setOpen} />
    </>
  )
}
