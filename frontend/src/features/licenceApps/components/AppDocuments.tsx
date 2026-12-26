import { useTranslation } from 'react-i18next'
import { FileUpload } from '@/shared/files/FileUpload'
import type { LicenceApp } from '../api/licenceAppApi'

/** The required papers of one's own licence application: what is there and an upload for each.
 * `endpoint` is the upload URL (a citizen's own; staff use the default). */
export function AppDocuments({
  app,
  endpoint,
  busy,
  onUploaded,
}: {
  app: LicenceApp
  endpoint?: string
  busy: boolean
  onUploaded: (key: string, fileId: string) => void
}) {
  const { t } = useTranslation('licences')
  const rows = app.required_documents.filter(
    (d) => d.required || app.documents.some((x) => x.key === d.key),
  )
  if (rows.length === 0)
    return <p className="m-0 text-sm text-muted">{t('apps.app.noDocuments')}</p>
  return (
    <ul className="m-0 grid list-none gap-3 p-0">
      {rows.map((d) => {
        const added = app.documents.filter((x) => x.key === d.key)
        return (
          <li key={d.key} className="grid gap-1">
            <span className="font-semibold">
              {t(`apps.docs.${d.key}`)}{' '}
              <span className="text-xs text-muted">
                ({d.required ? t('apps.app.required') : t('apps.app.optional')}
                {d.missing ? ` · ${t('apps.app.missing')}` : ''})
              </span>
            </span>
            {added.map((x) => (
              <span key={x.id} className="text-sm">
                {x.file_name} · {t(`apps.docStatus.${x.status}`)}
                {x.status === 'REJECTED' && x.remarks ? `: ${x.remarks}` : ''}
              </span>
            ))}
            <FileUpload
              purpose="APPLICATION_DOC"
              {...(endpoint ? { endpoint } : {})}
              disabled={busy}
              onUploaded={(file) => onUploaded(d.key, file.id)}
            />
          </li>
        )
      })}
    </ul>
  )
}
