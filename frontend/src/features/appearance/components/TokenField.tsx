import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { isHex } from '../lib/contrast'
import type { FontDef, TokenDef } from '../types'

interface Props<V> {
  def: TokenDef
  value: V
  onChange: (value: V) => void
}

function label(def: TokenDef, lang: 'bn' | 'en') {
  return {
    name: lang === 'bn' ? def.label_bn : def.label_en,
    hint: lang === 'bn' ? def.hint_bn : def.hint_en,
  }
}

/** A colour: the picker and a hex box. The box takes a value only when it is a full `#RRGGBB`. */
export function ColourToken({ def, value, onChange }: Props<string>) {
  const lang = useLang()
  const { name, hint } = label(def, lang)
  const [text, setText] = useState(value)
  const [seen, setSeen] = useState(value)
  if (seen !== value) {
    setSeen(value)
    setText(value)
  }
  const bad = !isHex(text)
  return (
    <div className="grid grid-cols-[34px_1fr_110px] items-center gap-2 py-1">
      <input
        type="color"
        value={value.toLowerCase()} // only a full #RRGGBB ever reaches `value`
        onChange={(e) => onChange(e.target.value.toUpperCase())}
        aria-label={name}
        className="size-[30px] cursor-pointer rounded-md border border-line bg-transparent p-0"
      />
      <span className="grid text-sm leading-tight">
        {name}
        {hint ? <small className="text-xs text-muted">{hint}</small> : null}
      </span>
      <input
        type="text"
        value={text}
        spellCheck={false}
        maxLength={7}
        aria-label={`${name} (hex)`}
        aria-invalid={bad}
        onChange={(e) => {
          const next = e.target.value.trim()
          setText(next)
          if (isHex(next)) onChange(next.toUpperCase())
        }}
        className={cn(
          'h-8 w-full rounded-md border bg-surface px-2 font-mono text-[13px]',
          bad ? 'border-bad' : 'border-line',
        )}
      />
    </div>
  )
}

export function FontToken({ def, value, onChange, fonts }: Props<string> & { fonts: FontDef[] }) {
  const lang = useLang()
  const { name } = label(def, lang)
  return (
    <label className="grid gap-1 text-sm">
      {name}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 rounded-md border border-line bg-surface px-2"
      >
        {fonts.map((f) => (
          <option key={f.id} value={f.id}>
            {lang === 'bn' ? f.label_bn : f.label_en}
          </option>
        ))}
      </select>
    </label>
  )
}

export function RadiusToken({ def, value, onChange, max }: Props<number> & { max: number }) {
  const lang = useLang()
  const { name } = label(def, lang)
  return (
    <label className="grid gap-1 text-sm">
      <span>
        {name} <b>{value}</b> px
      </span>
      <input
        type="range"
        min={0}
        max={max}
        step={1}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full"
      />
    </label>
  )
}

export function SizeToken({ def, value, onChange }: Props<string>) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const { name } = label(def, lang)
  return (
    <label className="grid gap-1 text-sm">
      {name}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 rounded-md border border-line bg-surface px-2"
      >
        <option value="normal">{t('appearance.size.normal')}</option>
        <option value="large">{t('appearance.size.large')}</option>
      </select>
    </label>
  )
}
