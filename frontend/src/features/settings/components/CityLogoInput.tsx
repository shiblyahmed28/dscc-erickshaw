import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { cityLogoSrc, useCity } from '@/shared/city/city'
import { FileUpload } from '@/shared/files/FileUpload'

/** The logo setting (X2.5): upload an image and its file id becomes the value, or go back to the
 * logo that ships with the system (the empty value). The server checks it is an image. */
export function CityLogoInput({
  label,
  draft,
  onChange,
}: {
  label: string
  draft: string
  onChange: (fileId: string) => void
}) {
  const { t } = useTranslation('settings')
  const city = useCity()
  const [name, setName] = useState('')
  return (
    <div className="grid gap-2">
      <span className="text-sm font-medium">{label}</span>
      {draft === '' ? (
        <img
          src={cityLogoSrc({ ...city, logo_url: null })}
          alt=""
          width={64}
          height={64}
          className="size-16 rounded-full bg-white object-contain"
        />
      ) : null}
      <p className="m-0 text-sm text-muted" data-testid="logo-state">
        {draft === ''
          ? t('registry.logoBundled')
          : t('registry.logoChosen', { name: name || draft })}
      </p>
      <FileUpload
        purpose="OTHER"
        onUploaded={(file) => {
          setName(file.original_name ?? '')
          onChange(file.id)
        }}
      />
      <p className="m-0 text-[12.5px] text-muted">{t('registry.logoHint')}</p>
      {draft !== '' ? (
        <Button
          type="button"
          variant="outline"
          className="min-h-11 justify-self-start"
          onClick={() => {
            setName('')
            onChange('')
          }}
        >
          {t('registry.logoUse')}
        </Button>
      ) : null}
    </div>
  )
}
