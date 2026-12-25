import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Label } from '@/shared/components/ui/label'
import { FileUpload } from '@/shared/files/FileUpload'
import type { UploadedFile } from '@/shared/files/upload'
import { useFileUrl } from '@/shared/files/useFileUrl'
import { shortHash, type FilePurpose } from '@/shared/files/validation'

const PURPOSES: FilePurpose[] = [
  'PERSON_DOC',
  'APPLICATION_DOC',
  'VEHICLE_PHOTO',
  'EVIDENCE',
  'GENERATED_PDF',
  'IMPORT',
  'REPORT_EXPORT',
  'OTHER',
]

/** Development-only demo of FileUpload and useFileUrl (route exists only when import.meta.env.DEV). */
export default function DevUploadPage() {
  const { t } = useTranslation('files')
  const [purpose, setPurpose] = useState<FilePurpose>('PERSON_DOC')
  const [uploaded, setUploaded] = useState<UploadedFile | null>(null)
  const [wantUrl, setWantUrl] = useState(false)
  const link = useFileUrl(uploaded?.id, { enabled: wantUrl })

  return (
    <div className="grid max-w-2xl gap-4">
      <PageHeader title={t('dev.title')} subtitle={t('dev.intro')} />
      <div className="grid gap-1.5">
        <Label htmlFor="dev-purpose">{t('dev.purpose')}</Label>
        <select
          id="dev-purpose"
          value={purpose}
          onChange={(e) => setPurpose(e.target.value as FilePurpose)}
          className="min-h-11 rounded-md border border-line bg-surface px-2 text-ink"
        >
          {PURPOSES.map((p) => (
            <option key={p} value={p}>
              {t(`purpose.${p}`)}
            </option>
          ))}
        </select>
      </div>
      <FileUpload
        key={purpose}
        purpose={purpose}
        onUploaded={(f) => {
          setUploaded(f)
          setWantUrl(false)
        }}
      />
      {uploaded ? (
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-sm text-muted">
            {t('upload.hash', { hash: shortHash(uploaded.sha256) })}
          </span>
          {link.data ? (
            <Button asChild>
              <a href={link.data.url} target="_blank" rel="noreferrer">
                {t('download.open')}
              </a>
            </Button>
          ) : (
            <Button onClick={() => setWantUrl(true)} disabled={link.isFetching}>
              {t('download.open')}
            </Button>
          )}
          <span className="text-sm text-muted">{t('download.expires')}</span>
          {link.isError ? (
            <span role="alert" className="text-sm text-bad">
              {t('download.failed')}
            </span>
          ) : null}
          <Button asChild variant="outline">
            <Link to="/admin/audit">{t('dev.auditLink')}</Link>
          </Button>
        </div>
      ) : null}
    </div>
  )
}
