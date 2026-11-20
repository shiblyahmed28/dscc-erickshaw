import { useId, useRef, type ChangeEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { parseGeometry, type GeometryKind } from '../geojson'

interface Props {
  kind: GeometryKind
  value: string
  onChange: (text: string) => void
  /** True when an existing shape is kept if this stays empty (edit mode). */
  optional?: boolean
}

/** Upload a .geojson file or paste GeoJSON; reports problems before anything is sent. */
export function GeoJsonInput({ kind, value, onChange, optional }: Props) {
  const { t } = useTranslation('geo')
  const id = useId()
  const fileRef = useRef<HTMLInputElement>(null)
  const result = value.trim() === '' ? null : parseGeometry(value, kind)

  const onFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) onChange(await file.text())
    if (fileRef.current) fileRef.current.value = ''
  }

  return (
    <fieldset className="grid gap-2 rounded-lg border border-line p-3">
      <legend className="px-1 font-semibold">{t('geometry.title')}</legend>
      <p className="m-0 text-[12.5px] text-muted">
        {t(`geometry.${kind}`)}
        {optional ? ` · ${t('geometry.keep')}` : ''}
      </p>
      <label htmlFor={`${id}-file`} className="text-sm">
        {t('geometry.upload')}
      </label>
      <input
        id={`${id}-file`}
        ref={fileRef}
        type="file"
        accept=".geojson,.json,application/geo+json,application/json"
        onChange={(e) => void onFile(e)}
      />
      <label htmlFor={`${id}-text`} className="text-sm">
        {t('geometry.paste')}
      </label>
      <textarea
        id={`${id}-text`}
        rows={5}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        spellCheck={false}
        className="w-full rounded-md border border-line bg-surface p-2 font-mono text-xs text-ink"
      />
      {result === null ? (
        optional ? null : (
          <p className="m-0 text-[12.5px] text-muted">{t('geometry.empty')}</p>
        )
      ) : result.ok ? (
        <p role="status" className="m-0 text-[12.5px] text-good">
          {t('geometry.ready')}
        </p>
      ) : (
        <p role="alert" className="m-0 text-[12.5px] text-bad">
          {t(`geometry.${result.error}`)}
        </p>
      )}
    </fieldset>
  )
}
