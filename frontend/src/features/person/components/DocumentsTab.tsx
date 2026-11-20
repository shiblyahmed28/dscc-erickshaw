import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { apiFetch } from '@/shared/api/client'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useDocuments, usePersonActions } from '../api/personApi'
import type { DocumentType } from '../types'

const TYPES: DocumentType[] = ['NID_COPY', 'PHOTO', 'TRAINING_CERT', 'MEDICAL', 'OTHER']
const VARIANT: Record<string, ChipVariant> = {
  PENDING: 'neutral',
  VERIFIED: 'good',
  REJECTED: 'critical',
}

function OpenLink({ fileId, name }: { fileId: string; name: string }) {
  const apiError = useApiError()
  const open = async () => {
    try {
      // a fresh 5-minute link every time; the server checks access first
      const link = await apiFetch<FileUrl>(`/core/files/${fileId}/url/`)
      window.open(link.url, '_blank', 'noopener,noreferrer')
    } catch (e) {
      toast.error(apiError(e))
    }
  }
  return (
    <button type="button" className="text-left font-semibold underline" onClick={() => void open()}>
      {name}
    </button>
  )
}

/** Documents of one person: upload with `FileUpload` (purpose PERSON_DOC), then verify or reject. */
export function DocumentsTab({ personId, mode }: { personId: string; mode: string }) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const apiError = useApiError()
  const docs = useDocuments(personId)
  const actions = usePersonActions(personId)
  const [type, setType] = useState<DocumentType>('NID_COPY')

  const run = async (fn: () => Promise<unknown>) => {
    try {
      await fn()
      await docs.refetch()
      toast.success(t('documents.saved'))
    } catch (e) {
      toast.error(apiError(e))
    }
  }

  return (
    <div className="grid gap-4">
      {mode === 'manual' ? (
        <p className="m-0 text-sm text-muted">{t('documents.manualNote')}</p>
      ) : null}
      <Can perm={['person.edit', 'person.create']}>
        <div className="grid items-end gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[1fr_2fr]">
          <Field label={t('documents.type')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={type}
                onChange={(e) => setType(e.target.value as DocumentType)}
              >
                {TYPES.map((d) => (
                  <option key={d} value={d}>
                    {t(`documents.types.${d}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <FileUpload
            purpose="PERSON_DOC"
            onUploaded={(file) =>
              void run(() => actions.addDocument.mutateAsync({ doc_type: type, file_id: file.id }))
            }
          />
        </div>
      </Can>
      {docs.data && docs.data.length > 0 ? (
        <ul className="m-0 grid list-none gap-2 p-0">
          {docs.data.map((d) => (
            <li
              key={d.id}
              className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <span className="font-semibold">{t(`documents.types.${d.doc_type}`)}</span>
              <OpenLink fileId={d.file} name={d.original_name} />
              <StatusChip variant={VARIANT[d.status] ?? 'neutral'}>
                {t(`documents.status.${d.status}`)}
              </StatusChip>
              <span className="text-xs text-muted">{formatDate(d.created_at, lang)}</span>
              {d.status === 'PENDING' ? (
                <Can perm="person.verify_nid">
                  <span className="ms-auto flex gap-2">
                    <Button
                      size="sm"
                      onClick={() =>
                        void run(() =>
                          actions.verifyDocument.mutateAsync({ docId: d.id, status: 'VERIFIED' }),
                        )
                      }
                    >
                      {t('documents.verify')}
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        void run(() =>
                          actions.verifyDocument.mutateAsync({ docId: d.id, status: 'REJECTED' }),
                        )
                      }
                    >
                      {t('documents.reject')}
                    </Button>
                  </span>
                </Can>
              ) : null}
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title={t('documents.empty')} />
      )}
    </div>
  )
}
