import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { useSetSignature } from '../api/staffProfileApi'
import type { StaffProfile } from '../types'
import { StaffImage } from './StaffImage'

/** Admin only: the signature that prints on plates, cards and Mushak-6.3 (PNG, transparent). */
export function SignatureTab({ profile, userId }: { profile: StaffProfile; userId: string }) {
  const { t } = useTranslation('iam')
  const apiError = useApiError()
  const save = useSetSignature(userId)
  return (
    <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
      <p className="m-0 text-sm text-muted">{t('staff.signatureHint')}</p>
      <div className="rounded-lg bg-white p-2">
        <StaffImage
          fileId={profile.signature_file}
          alt={t('staff.signature')}
          empty={t('staff.noSignature')}
          className="h-24 w-64"
        />
      </div>
      <FileUpload
        purpose="STAFF_SIGNATURE"
        onUploaded={(f) =>
          save
            .mutateAsync(f.id)
            .then(() => toast.success(t('staff.saved')))
            .catch((e: unknown) => toast.error(apiError(e)))
        }
      />
      {profile.signature_file ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          onClick={() =>
            void save
              .mutateAsync(null)
              .then(() => toast.success(t('staff.saved')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }
        >
          {t('staff.removeSignature')}
        </Button>
      ) : null}
    </section>
  )
}
