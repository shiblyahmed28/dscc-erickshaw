import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { parseIntList, parseStringList, ruleWord, schemaKind } from '../lib/ruleValue'
import type { JsonSchema } from '../types'

interface Props {
  schema: JsonSchema
  value: unknown
  onChange: (next: unknown) => void
  label: string
}

/** One input per rule schema: integer, boolean, enum, list of integers/strings, or an object. */
export function RuleValueInput({ schema, value, onChange, label }: Props) {
  const { t } = useTranslation('settings')
  const kind = schemaKind(schema)
  // a list is typed as text and parsed on every keystroke; keep the text while it is incomplete
  const [text, setText] = useState(Array.isArray(value) ? value.join(', ') : '')

  if (kind === 'integer') {
    return (
      <TextField
        label={label}
        type="number"
        min={schema.minimum}
        value={typeof value === 'number' ? String(value) : ''}
        onChange={(e) => onChange(e.target.value === '' ? undefined : Number(e.target.value))}
      />
    )
  }
  if (kind === 'boolean') {
    return (
      <label className="flex min-h-11 items-center gap-2">
        <input
          type="checkbox"
          checked={value === true}
          onChange={(e) => onChange(e.target.checked)}
        />
        <span>{label}</span>
      </label>
    )
  }
  if (kind === 'enum') {
    return (
      <Field label={label}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={String(value ?? '')}
            onChange={(e) => onChange(e.target.value)}
          >
            {(schema.enum ?? []).map((option) => (
              <option key={String(option)} value={String(option)}>
                {ruleWord(String(option), t)}
              </option>
            ))}
          </select>
        )}
      </Field>
    )
  }
  if (kind === 'intList' || kind === 'stringList') {
    return (
      <TextField
        label={label}
        hint={t('rules.list.hint')}
        value={text}
        onChange={(e) => {
          setText(e.target.value)
          onChange(
            kind === 'intList' ? parseIntList(e.target.value) : parseStringList(e.target.value),
          )
        }}
      />
    )
  }
  const current = (value ?? {}) as Record<string, unknown>
  return (
    <fieldset className="grid gap-3 rounded-lg border border-line p-3">
      <legend className="px-1 font-semibold">{label}</legend>
      {Object.entries(schema.properties ?? {}).map(([name, child]) => (
        <RuleValueInput
          key={name}
          schema={child}
          label={ruleWord(name, t)}
          value={current[name]}
          onChange={(v) => onChange({ ...current, [name]: v })}
        />
      ))}
    </fieldset>
  )
}
