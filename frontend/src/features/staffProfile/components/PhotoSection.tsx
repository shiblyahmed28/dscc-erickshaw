import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { FileUpload } from '@/shared/files/FileUpload'
import { useSetPhoto } from '../api/staffProfileApi'
import type { StaffProfile } from '../types'
import { StaffImage } from './StaffImage'

/** The profile photo: staff change their own; an admin changes anyone's. */
export function PhotoSection({ profile, userId }: { profile: StaffProfile; userId?: string }) {
  const { t } = useTranslation('iam')
  const apiError = useApiError()
  const setPhoto = useSetPhoto(userId)
  return (
    <section className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-[8rem_1fr]">
      <StaffImage
        fileId={profile.photo_file}
        alt={t('staff.photo')}
        empty={t('staff.noPhoto')}
        className="size-32"
      />
      <div className="grid content-start gap-2">
        <h3 className="m-0 text-sm font-semibold">{t('staff.photo')}</h3>
        <FileUpload
          purpose="STAFF_PHOTO"
          onUploaded={(f) =>
            setPhoto
              .mutateAsync(f.id)
              .then(() => toast.success(t('staff.saved')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }
        />
      </div>
    </section>
  )
}
