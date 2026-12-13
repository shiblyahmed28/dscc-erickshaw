import { type ReactNode, useId } from 'react'
import { ArrowDown, ArrowUp, GripVertical, Plus, Trash2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { cn } from '@/shared/utils/cn'
import { str } from '../lib'
import type { BlockData } from '../types'

const AREA =
  'min-h-20 w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50'

/** One text in Bangla and in English side by side (both are required wherever the page shows it). */
export function BiField({
  label,
  data,
  name,
  onChange,
  area = false,
  hint,
}: {
  label: string
  data: BlockData
  name: string
  onChange: (key: string, value: string) => void
  area?: boolean
  hint?: string
}) {
  const id = useId()
  const Control = area ? 'textarea' : Input
  return (
    <fieldset className="grid gap-1 border-0 p-0">
      <legend className="mb-1 text-sm font-medium">{label}</legend>
      {hint ? <p className="m-0 text-xs text-muted">{hint}</p> : null}
      <div className="grid gap-2 md:grid-cols-2">
        {(['bn', 'en'] as const).map((lang) => (
          <div key={lang} className="grid gap-1">
            <Label htmlFor={`${id}-${lang}`} className="text-xs text-muted">
              {lang === 'bn' ? 'বাংলা' : 'English'}
            </Label>
            <Control
              id={`${id}-${lang}`}
              lang={lang}
              className={area ? AREA : undefined}
              value={str(data, `${name}_${lang}`)}
              onChange={(e) => onChange(`${name}_${lang}`, e.target.value)}
            />
          </div>
        ))}
      </div>
    </fieldset>
  )
}

export function TextField({
  label,
  value,
  onChange,
  type = 'text',
}: {
  label: string
  value: string
  onChange: (v: string) => void
  type?: string
}) {
  const id = useId()
  return (
    <div className="grid gap-1">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} type={type} value={value} onChange={(e) => onChange(e.target.value)} />
    </div>
  )
}

export function SelectField({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: { value: string; label: string }[]
  onChange: (v: string) => void
}) {
  const id = useId()
  return (
    <div className="grid gap-1">
      <Label htmlFor={id}>{label}</Label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 w-full rounded-md border border-input bg-transparent px-2 text-sm"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}

export function Check({
  label,
  checked,
  onChange,
}: {
  label: string
  checked: boolean
  onChange: (v: boolean) => void
}) {
  return (
    <label className="flex min-h-9 items-center gap-2 text-sm">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      {label}
    </label>
  )
}

/**
 * A reorderable list: drag the handle, or use the arrow buttons (the keyboard and the phone).
 * `onMove` gets the new order of the item ids.
 */
export function SortableList<T extends { id: string }>({
  items,
  onMove,
  render,
  label,
}: {
  items: T[]
  onMove: (ids: string[]) => void
  render: (item: T, index: number) => ReactNode
  label: string
}) {
  const { t } = useTranslation('homepage')
  const ids = items.map((i) => i.id)
  const move = (from: number, to: number) => {
    if (to < 0 || to >= ids.length || from === to) return
    const next = [...ids]
    const [one] = next.splice(from, 1)
    if (one === undefined) return
    next.splice(to, 0, one)
    onMove(next)
  }
  return (
    <ul aria-label={label} className="m-0 grid list-none gap-2 p-0">
      {items.map((item, i) => (
        <li
          key={item.id}
          draggable
          onDragStart={(e) => e.dataTransfer.setData('text/plain', String(i))}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            move(Number(e.dataTransfer.getData('text/plain')), i)
          }}
          className="flex items-stretch gap-2 rounded-lg border border-line bg-card"
        >
          <span className="flex cursor-grab items-center px-1 text-muted" aria-hidden>
            <GripVertical className="size-4" />
          </span>
          <div className="min-w-0 flex-1 py-2">{render(item, i)}</div>
          <div className="flex flex-col justify-center gap-1 pr-1">
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={t('move.up')}
              disabled={i === 0}
              onClick={() => move(i, i - 1)}
            >
              <ArrowUp />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={t('move.down')}
              disabled={i === items.length - 1}
              onClick={() => move(i, i + 1)}
            >
              <ArrowDown />
            </Button>
          </div>
        </li>
      ))}
    </ul>
  )
}

/** The rows of a list inside a block (steps, questions, ...): add, remove and reorder by arrows. */
export function RowsEditor({
  title,
  rows,
  onChange,
  blank,
  row,
  max = 60,
}: {
  title: string
  rows: Record<string, unknown>[]
  onChange: (rows: Record<string, unknown>[]) => void
  blank: () => Record<string, unknown>
  row: (r: Record<string, unknown>, set: (key: string, value: unknown) => void) => ReactNode
  max?: number
}) {
  const { t } = useTranslation('homepage')
  const set = (i: number, key: string, value: unknown) =>
    onChange(rows.map((r, j) => (j === i ? { ...r, [key]: value } : r)))
  const swap = (i: number, j: number) => {
    if (j < 0 || j >= rows.length) return
    const a = rows[i]
    const b = rows[j]
    if (!a || !b) return
    const next = [...rows]
    next[i] = b
    next[j] = a
    onChange(next)
  }
  return (
    <div className="grid gap-2">
      <p className="m-0 text-sm font-medium">{title}</p>
      {rows.map((r, i) => (
        <div key={i} className={cn('grid gap-2 rounded-lg border border-line p-3')}>
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-muted">{i + 1}</span>
            <span className="flex gap-1">
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={t('move.up')}
                disabled={i === 0}
                onClick={() => swap(i, i - 1)}
              >
                <ArrowUp />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={t('move.down')}
                disabled={i === rows.length - 1}
                onClick={() => swap(i, i + 1)}
              >
                <ArrowDown />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={t('rows.remove')}
                onClick={() => onChange(rows.filter((_, j) => j !== i))}
              >
                <Trash2 />
              </Button>
            </span>
          </div>
          {row(r, (key, value) => set(i, key, value))}
        </div>
      ))}
      <div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={rows.length >= max}
          onClick={() => onChange([...rows, blank()])}
        >
          <Plus /> {t('rows.add')}
        </Button>
      </div>
    </div>
  )
}
