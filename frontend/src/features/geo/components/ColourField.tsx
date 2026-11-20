import { useTranslation } from 'react-i18next'
import { PlateBadge } from '@/shared/components/PlateBadge'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { isHex, MIN_TEXT_CONTRAST, whiteTextRatio } from '@/shared/utils/colour'
import { cn } from '@/shared/utils/cn'
import { Field, TextField } from '@/features/iam/components/fields'

interface Props {
  value: string
  onChange: (next: string) => void
  areaBn: string
  areaEn: string
}

/** Colour picker + hex input with the white-text contrast indicator and a live plate preview. */
export function ColourField({ value, onChange, areaBn, areaEn }: Props) {
  const { t } = useTranslation('geo')
  const lang = useLang()
  const ratio = whiteTextRatio(value)
  const ok = ratio !== null && ratio >= MIN_TEXT_CONTRAST
  const message =
    ratio === null
      ? t('zones.contrastBad')
      : ok
        ? t('zones.contrastOk', { min: formatNumber(MIN_TEXT_CONTRAST, lang, { decimals: 1 }) })
        : t('zones.contrastLow', { min: formatNumber(MIN_TEXT_CONTRAST, lang, { decimals: 1 }) })
  return (
    <div className="grid gap-2">
      <div className="grid grid-cols-[auto_1fr] items-end gap-3">
        <Field label={t('zones.pick')}>
          {(id) => (
            <input
              id={id}
              type="color"
              value={isHex(value) ? value : '#000000'}
              onChange={(e) => onChange(e.target.value.toUpperCase())}
              className="h-11 w-14 cursor-pointer rounded-md border border-line bg-surface p-1"
            />
          )}
        </Field>
        <TextField
          label={t('zones.colourHex')}
          value={value}
          maxLength={7}
          onChange={(e) => onChange(e.target.value.toUpperCase())}
        />
      </div>
      <div className="flex flex-wrap items-center gap-3 text-[13px]">
        <PlateBadge
          colour={isHex(value) ? value : '#555555'}
          areaBn={areaBn}
          areaEn={areaEn}
          serial={1234}
        />
        <span className="text-muted">{t('zones.plate')}</span>
        {ratio !== null ? (
          <span data-testid="contrast" className="text-muted">
            {t('zones.contrast', { ratio: formatNumber(ratio, lang, { decimals: 2 }) })}
          </span>
        ) : null}
        <span
          role={ok ? undefined : 'status'}
          className={cn('font-semibold', ok ? 'text-good' : 'text-bad')}
        >
          {message}
        </span>
      </div>
    </div>
  )
}
