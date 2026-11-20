import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { FileUpload } from '@/shared/files/FileUpload'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { useVehicleActions } from '../api/vehicleApi'
import { PHOTO_VIEWS, type PhotoView, type VehiclePhoto } from '../types'

function Thumb({ photo, alt }: { photo: VehiclePhoto; alt: string }) {
  const link = useQuery({
    queryKey: ['files', photo.file, 'url'],
    queryFn: () => apiFetch<FileUrl>(`/core/files/${photo.file}/url/`),
    staleTime: 4 * 60_000,
  })
  return link.data ? (
    <img src={link.data.url} alt={alt} className="h-32 w-full rounded-md object-cover" />
  ) : (
    <div className="h-32 w-full animate-pulse rounded-md bg-soft" aria-hidden />
  )
}

/** The six photo slots. A new upload replaces the current one; the old file stays as history. */
export function PhotoGrid({ vehicleId, photos }: { vehicleId: string; photos: VehiclePhoto[] }) {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const actions = useVehicleActions(vehicleId)
  const current = new Map(photos.filter((p) => p.is_current).map((p) => [p.view, p]))

  const save = async (view: PhotoView, fileId: string) => {
    try {
      await actions.setPhoto.mutateAsync({ view, file_id: fileId })
      toast.success(t('photo.saved'))
    } catch (e) {
      toast.error(apiError(e))
    }
  }

  return (
    <ul
      className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2 lg:grid-cols-3"
      aria-label={t('detail.photos')}
    >
      {PHOTO_VIEWS.map((view) => {
        const photo = current.get(view)
        return (
          <li
            key={view}
            data-testid={`photo-${view}`}
            className="grid gap-2 rounded-xl border border-line bg-surface p-3"
          >
            <span className="text-sm font-semibold">{t(`photo.${view}`)}</span>
            {photo ? (
              <Thumb photo={photo} alt={t(`photo.${view}`)} />
            ) : (
              <p className="m-0 grid h-32 place-items-center rounded-md border border-dashed border-line text-sm text-muted">
                {t('photo.missing')}
              </p>
            )}
            <Can perm="vehicle.manage">
              <FileUpload purpose="VEHICLE_PHOTO" onUploaded={(f) => void save(view, f.id)} />
            </Can>
          </li>
        )
      })}
    </ul>
  )
}
