import { useState, type ComponentProps } from 'react'
import { useTranslation } from 'react-i18next'
import { Field } from '@/features/iam/components/fields'
import { Input } from '@/shared/components/ui/input'
import { nidState } from '@/features/person/lib/nid'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

interface Props extends Omit<ComponentProps<'input'>, 'value' | 'onChange'> {
  label: string
  /** The normalised value (ASCII digits). */
  value: string
  /** Called with the normalised value: Bangla digits, spaces and dashes are already converted. */
  onValueChange: (digits: string) => void
  error?: string | undefined
}

/**
 * NID field: accepts Bangla or ASCII digits, shows how many digits were typed and which lengths are
 * valid (10, 13 or 17), and hands the normalised number to the form. Never an `autoComplete` target.
 */
export function NidInput({ label, value, onValueChange, error, ...input }: Props) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const [touched, setTouched] = useState(false)
  const { digits, state } = nidState(value)
  const count = formatNumber(digits.length, lang)
  const problem =
    error ??
    (touched && (state === 'invalid' || state === 'partial') ? t('nid.invalid') : undefined)
  const hint =
    state === 'valid'
      ? t('nid.valid', { count })
      : t('nid.hint', {
          count,
          a: formatNumber(10, lang),
          b: formatNumber(13, lang),
          c: formatNumber(17, lang),
        })
  return (
    <Field label={label} error={problem} hint={hint}>
      {(id, describedBy) => (
        <Input
          id={id}
          inputMode="numeric"
          autoComplete="off"
          spellCheck={false}
          aria-invalid={problem ? true : undefined}
          aria-describedby={describedBy}
          className="h-11 font-mono tracking-wider"
          value={value}
          onChange={(e) => onValueChange(nidState(e.target.value).digits)}
          onBlur={() => setTouched(true)}
          {...input}
        />
      )}
    </Field>
  )
}
