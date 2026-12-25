import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { formatNumber, pickLang, formatZone } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { useAreaById, useAreaSearch, useWardOptions, type AreaOption } from './addressApi'
import type { AddressValue } from './address'
import { wardLabel } from './wardLabel'

interface Props {
  value: AddressValue
  onChange: (next: AddressValue) => void
  /** Shows the "outside Dhaka South City Corporation" switch (permanent address only). */
  allowOutside?: boolean
  /** The area (or the typed area plus ward) must be given; the owner's present address. */
  required?: boolean
  /** Error keys from ``addressProblems`` (``area``, ``ward``, ``outside``). */
  problems?: string[]
  /** Heading of the block (e.g. "Present address"). */
  legend: string
  /** The ward and zone come from elsewhere (a garage's map pin decides them). */
  hideWard?: boolean
  className?: string
}

const OTHER = '__other__'

function useDebounced<T>(value: T, ms = 200): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const id = window.setTimeout(() => setV(value), ms)
    return () => window.clearTimeout(id)
  }, [value, ms])
  return v
}

/** Area dropdown (searchable, keyboard friendly) + editable ward + house/road line. Choosing an
 * area fills the ward and the colour zone; changing the ward is allowed and flagged; "Other" lets
 * the person type an area that is not listed; a permanent address may be outside the city. */
export function AddressFields({
  value,
  onChange,
  allowOutside = false,
  required = false,
  problems = [],
  legend,
  hideWard = false,
  className,
}: Props) {
  const { t } = useTranslation('geo')
  const lang = useLang()
  const uid = useId()
  const listId = `${uid}-list`
  const wards = useWardOptions()
  const saved = useAreaById(value.area)
  const [picked, setPicked] = useState<AreaOption | null>(null)
  const area = picked?.id === value.area ? picked : (saved.data ?? null)
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [otherMode, setOtherMode] = useState(value.area_other_text !== '')
  const q = useDebounced(text.trim())
  const results = useAreaSearch(q, open)
  const inputRef = useRef<HTMLInputElement>(null)
  // the list holds every area of the city: keep the row the arrow keys are on in view
  useEffect(() => {
    if (open) document.getElementById(`${listId}-${active}`)?.scrollIntoView?.({ block: 'nearest' })
  }, [active, open, listId])

  const label = (a: AreaOption) => pickLang(a as unknown as Record<string, unknown>, 'name', lang)
  const rows = results.data ?? []
  const options: (AreaOption | typeof OTHER)[] = [...rows, OTHER]

  const choose = (opt: AreaOption | typeof OTHER) => {
    setOpen(false)
    if (opt === OTHER) {
      setOtherMode(true)
      setPicked(null)
      onChange({ ...value, area: null, area_other_text: text.trim(), ward: null })
      return
    }
    setOtherMode(false)
    setPicked(opt)
    setText('')
    onChange({ ...value, area: opt.id, area_other_text: '', ward: opt.ward })
  }
  const clearArea = () => {
    setPicked(null)
    setOtherMode(false)
    setText('')
    onChange({ ...value, area: null, area_other_text: '', ward: null })
    inputRef.current?.focus()
  }
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setOpen(true)
      setActive((i) => Math.min(i + 1, options.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter' && open && options[active] !== undefined) {
      e.preventDefault()
      choose(options[active])
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  const wardList = wards.data ?? []
  const ward = wardList.find((w) => w.id === value.ward) ?? null
  const changedWard = area !== null && value.ward !== null && value.ward !== area.ward
  const zoneOf = area ?? ward // the area's zone wins over a changed ward (decision R-D3)
  const err = (k: string) => (problems.includes(k) ? t(`address.problem.${k}`) : undefined)

  return (
    <fieldset className={cn('grid gap-3 sm:col-span-2 sm:grid-cols-2', className)}>
      <legend className="mb-1 text-sm font-medium">{legend}</legend>
      {allowOutside ? (
        <label className="flex min-h-11 items-center gap-2 sm:col-span-2">
          <input
            type="checkbox"
            checked={value.is_outside_dscc}
            onChange={(e) => onChange({ ...value, is_outside_dscc: e.target.checked })}
          />
          {t('address.outside')}
        </label>
      ) : null}
      {value.is_outside_dscc ? (
        <TextField
          label={t('address.outsideText')}
          hint={t('address.outsideHint')}
          value={value.outside_text}
          error={err('outside')}
          onChange={(e) => onChange({ ...value, outside_text: e.target.value })}
          className="sm:col-span-2"
        />
      ) : (
        <>
          <Field
            label={`${t('address.area')}${required ? ' *' : ''}`}
            error={err('area')}
            className="sm:col-span-2"
          >
            {(id, describedBy) =>
              area !== null || otherMode ? (
                <div className="flex min-h-11 items-center gap-2 rounded-md border border-line bg-surface px-2">
                  {area !== null ? (
                    <span className="flex-1">
                      {label(area)} ·{' '}
                      {t('address.wardShort', { n: formatNumber(area.ward_number, lang) })}
                    </span>
                  ) : (
                    <input
                      id={id}
                      aria-describedby={describedBy}
                      aria-label={t('address.otherName')}
                      placeholder={t('address.otherName')}
                      className="min-h-11 flex-1 bg-transparent text-ink"
                      value={value.area_other_text}
                      onChange={(e) => onChange({ ...value, area_other_text: e.target.value })}
                    />
                  )}
                  <button
                    type="button"
                    onClick={clearArea}
                    className="min-h-11 px-2 text-sm underline"
                  >
                    {t('address.change')}
                  </button>
                </div>
              ) : (
                <div className="relative">
                  <input
                    id={id}
                    ref={inputRef}
                    role="combobox"
                    aria-expanded={open}
                    aria-controls={listId}
                    aria-autocomplete="list"
                    aria-activedescendant={open ? `${listId}-${active}` : undefined}
                    aria-describedby={describedBy}
                    autoComplete="off"
                    placeholder={t('address.areaPlaceholder')}
                    className={cn(selectClass, 'text-ink')}
                    value={text}
                    onChange={(e) => {
                      setText(e.target.value)
                      setOpen(true)
                      setActive(0)
                    }}
                    onFocus={() => setOpen(true)}
                    onBlur={() => window.setTimeout(() => setOpen(false), 120)}
                    onKeyDown={onKey}
                  />
                  {open ? (
                    <ul
                      id={listId}
                      role="listbox"
                      aria-label={t('address.area')}
                      className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-md border border-line bg-surface shadow-lg"
                    >
                      {options.map((o, i) => (
                        <li
                          key={o === OTHER ? OTHER : o.id}
                          id={`${listId}-${i}`}
                          role="option"
                          aria-selected={i === active}
                          onMouseDown={(e) => {
                            e.preventDefault()
                            choose(o)
                          }}
                          className={cn(
                            'flex min-h-11 cursor-pointer items-center gap-2 px-3',
                            i === active && 'bg-muted/20',
                            // always reachable, however long the list is
                            o === OTHER &&
                              'sticky bottom-0 border-t border-line bg-surface font-medium',
                            o === OTHER && i === active && 'underline',
                          )}
                        >
                          {o === OTHER ? (
                            <span className="italic">{t('address.other')}</span>
                          ) : (
                            <>
                              <span
                                aria-hidden
                                className="size-3 rounded-full border border-line"
                                style={{ backgroundColor: o.colour_hex }}
                              />
                              <span className="flex-1">{label(o)}</span>
                              <span className="text-xs text-muted">
                                {t('address.wardShort', { n: formatNumber(o.ward_number, lang) })}
                              </span>
                            </>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              )
            }
          </Field>
          {hideWard ? null : (
            <>
              <Field label={t('address.ward')} error={err('ward')}>
                {(id, describedBy) => (
                  <select
                    id={id}
                    aria-describedby={describedBy}
                    className={selectClass}
                    value={value.ward ?? ''}
                    onChange={(e) => onChange({ ...value, ward: e.target.value || null })}
                  >
                    <option value="">{t('address.noWard')}</option>
                    {wardList.map((w) => (
                      <option key={w.id} value={w.id}>
                        {wardLabel(t, lang, w)}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
              <div className="grid content-start gap-1">
                <span className="text-sm font-medium">{t('address.zone')}</span>
                <span className="flex min-h-11 items-center gap-2" data-testid="address-zone">
                  {zoneOf ? (
                    <>
                      <span
                        aria-hidden
                        className="size-4 rounded-full border border-line"
                        style={{ backgroundColor: zoneOf.colour_hex }}
                      />
                      {formatZone(zoneOf.op_zone_code, lang)}
                    </>
                  ) : (
                    '—'
                  )}
                </span>
              </div>
              {changedWard ? (
                <p role="status" className="m-0 rounded-md bg-warn/15 p-2 text-sm sm:col-span-2">
                  {t('address.wardChanged')}
                </p>
              ) : null}
            </>
          )}
        </>
      )}
      <TextField
        label={t('address.line')}
        hint={t('address.lineHint')}
        value={value.address_line}
        onChange={(e) => onChange({ ...value, address_line: e.target.value })}
        className="sm:col-span-2"
      />
    </fieldset>
  )
}
