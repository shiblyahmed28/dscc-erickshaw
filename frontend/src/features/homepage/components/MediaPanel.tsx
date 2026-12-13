import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { useRemoveMedia, useSetSite, useUpdateMedia, useUploadMedia } from '../api/homepageApi'
import type { HomeMedia, Overview } from '../types'
import { mediaUrl } from '../lib'
import { BiField, TextField } from './fields'

/** The media library: upload (alt text in both languages is required for a picture), choose the
 * logo and the hero photo, edit the alt text, remove what nothing uses. */
export function MediaPanel({ overview, token }: { overview: Overview; token: string }) {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const upload = useUploadMedia()
  const setSite = useSetSite()
  const remove = useRemoveMedia()
  const [file, setFile] = useState<File | null>(null)
  const [alt, setAlt] = useState({ alt_bn: '', alt_en: '', title: '' })
  const { logo_id, hero_id } = overview.site
  return (
    <div className="grid gap-4">
      <form
        className="grid gap-3 rounded-lg border border-line p-4"
        onSubmit={(e) => {
          e.preventDefault()
          if (!file) return
          upload.mutate(
            { file, ...alt },
            {
              onSuccess: () => {
                toast.success(t('media.uploaded'))
                setFile(null)
                setAlt({ alt_bn: '', alt_en: '', title: '' })
              },
              onError: (err) => toast.error(apiError(err)),
            },
          )
        }}
      >
        <h3 className="m-0 text-base font-semibold">{t('media.upload')}</h3>
        <div className="grid gap-1">
          <Label htmlFor="media-file">{t('media.file')}</Label>
          <Input
            id="media-file"
            type="file"
            accept="image/png,image/jpeg,image/webp,application/pdf"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <p className="m-0 text-xs text-muted">{t('media.fileHint')}</p>
        </div>
        <BiField
          label={t('media.alt')}
          data={alt}
          name="alt"
          onChange={(k, v) => setAlt({ ...alt, [k]: v })}
          hint={t('media.altHint')}
        />
        <TextField
          label={t('media.title')}
          value={alt.title}
          onChange={(v) => setAlt({ ...alt, title: v })}
        />
        <div>
          <Button type="submit" disabled={!file || upload.isPending}>
            {t('media.uploadButton')}
          </Button>
        </div>
      </form>

      <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2 xl:grid-cols-3">
        {overview.media.map((m) => (
          <MediaCard
            key={m.id}
            media={m}
            token={token}
            isLogo={logo_id === m.id}
            isHero={hero_id === m.id}
            onLogo={() =>
              setSite.mutate(
                { logo_id: logo_id === m.id ? null : m.id, hero_id },
                { onError: (e) => toast.error(apiError(e)) },
              )
            }
            onHero={() =>
              setSite.mutate(
                { logo_id, hero_id: hero_id === m.id ? null : m.id },
                { onError: (e) => toast.error(apiError(e)) },
              )
            }
            onRemove={() =>
              remove.mutate(m.id, {
                onSuccess: () => toast.success(t('media.removed')),
                onError: (e) => toast.error(apiError(e)),
              })
            }
          />
        ))}
      </ul>
      {overview.media.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('media.none')}</p>
      ) : null}
    </div>
  )
}

function MediaCard({
  media,
  token,
  isLogo,
  isHero,
  onLogo,
  onHero,
  onRemove,
}: {
  media: HomeMedia
  token: string
  isLogo: boolean
  isHero: boolean
  onLogo: () => void
  onHero: () => void
  onRemove: () => void
}) {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const update = useUpdateMedia()
  const [alt, setAlt] = useState({ alt_bn: media.alt_bn, alt_en: media.alt_en })
  const image = media.kind === 'IMAGE'
  const dirty = alt.alt_bn !== media.alt_bn || alt.alt_en !== media.alt_en
  return (
    <li className="grid content-start gap-2 rounded-lg border border-line p-3">
      {image && token ? (
        <img
          src={mediaUrl(media.id, token)}
          alt={media.alt_en}
          className="h-32 w-full rounded bg-soft object-contain"
        />
      ) : (
        <div className="grid h-32 place-items-center rounded bg-soft text-sm">
          {media.title || 'PDF'}
        </div>
      )}
      <p className="m-0 text-xs text-muted">
        {media.mime} · {Math.round(media.size_bytes / 1024)} KB
        {isLogo ? ` · ${t('media.isLogo')}` : ''}
        {isHero ? ` · ${t('media.isHero')}` : ''}
      </p>
      {image ? (
        <>
          <BiField
            label={t('media.alt')}
            data={alt}
            name="alt"
            onChange={(k, v) => setAlt({ ...alt, [k]: v })}
          />
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              size="sm"
              disabled={!dirty || update.isPending}
              onClick={() =>
                update.mutate(
                  { id: media.id, ...alt },
                  {
                    onSuccess: () => toast.success(t('media.altSaved')),
                    onError: (e) => toast.error(apiError(e)),
                  },
                )
              }
            >
              {t('media.saveAlt')}
            </Button>
            <Button
              type="button"
              size="sm"
              variant={isLogo ? 'default' : 'outline'}
              onClick={onLogo}
            >
              {isLogo ? t('media.unsetLogo') : t('media.setLogo')}
            </Button>
            <Button
              type="button"
              size="sm"
              variant={isHero ? 'default' : 'outline'}
              onClick={onHero}
            >
              {isHero ? t('media.unsetHero') : t('media.setHero')}
            </Button>
          </div>
        </>
      ) : null}
      <div>
        <Button type="button" size="sm" variant="ghost" onClick={onRemove}>
          {t('media.remove')}
        </Button>
      </div>
    </li>
  )
}
