import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { useWards, useZones } from '@/features/geo/api/geoApi'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { SCOPE_TYPES, type Office, type ScopeType } from '../types'
import { Field, selectClass } from './fields'

interface Props {
  scopeType: ScopeType
  scopeIds: string[]
  onChange: (next: { scope_type: ScopeType; scope_ids: string[] }) => void
  /** Offices to choose from; without them the "offices" scope is not offered. */
  offices?: Office[]
  label?: string
  disabled?: boolean
}

/** The zones a role works in: all, or chosen operating zones, wards or offices (X10.1). Used by
 * the assignment of a role to a user and by a role's default zones. */
export function ScopePicker({ scopeType, scopeIds, onChange, offices, label, disabled }: Props) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const zones = useZones(scopeType === 'OP_ZONE')
  const wards = useWards(scopeType === 'WARD')
  const name = (o: object) => pickLang(o as Record<string, unknown>, 'name', lang)
  const types = offices ? SCOPE_TYPES : SCOPE_TYPES.filter((s) => s !== 'OFFICE')
  const toggle = (id: string) =>
    onChange({
      scope_type: scopeType,
      scope_ids: scopeIds.includes(id) ? scopeIds.filter((x) => x !== id) : [...scopeIds, id],
    })
  const box = (id: string, content: ReactNode) => (
    <label key={id} className="flex min-h-9 items-center gap-2">
      <input
        type="checkbox"
        checked={scopeIds.includes(id)}
        disabled={disabled}
        onChange={() => toggle(id)}
      />
      {content}
    </label>
  )

  return (
    <div className="grid gap-2">
      <Field label={label ?? t('form.scopeType')}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={scopeType}
            disabled={disabled}
            onChange={(e) => onChange({ scope_type: e.target.value as ScopeType, scope_ids: [] })}
          >
            {types.map((s) => (
              <option key={s} value={s}>
                {t(`scope.${s}`)}
              </option>
            ))}
          </select>
        )}
      </Field>
      {scopeType === 'OFFICE' ? (
        <div role="group" aria-label={t('form.scopeIds')} className="grid gap-1">
          {(offices ?? []).map((o) => box(o.id, <span>{name(o)}</span>))}
        </div>
      ) : null}
      {scopeType === 'OP_ZONE' ? (
        <div role="group" aria-label={t('form.scopeIds')} className="grid gap-1">
          {(zones.data ?? []).map((z) =>
            box(
              z.id,
              <>
                <ZoneSwatch
                  colour={z.colour_hex}
                  code={z.area_code_bn}
                  className="size-6 text-xs"
                />
                <span>{name(z)}</span>
              </>,
            ),
          )}
        </div>
      ) : null}
      {scopeType === 'WARD' ? (
        <div
          role="group"
          aria-label={t('form.scopeIds')}
          className="grid max-h-48 gap-1 overflow-y-auto"
        >
          {(wards.data ?? []).map((w) =>
            box(
              w.id,
              <>
                <span>{name(w)}</span>
                <span className="text-[12.5px] text-muted">{w.op_zone_code}</span>
              </>,
            ),
          )}
        </div>
      ) : null}
    </div>
  )
}

/** The zones of an assignment or a role in words: "All …", or the chosen zone names (X10.1). */
export function ScopeLabel({ scopeType, scopeIds }: { scopeType: string; scopeIds: string[] }) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const zones = useZones(scopeType === 'OP_ZONE')
  if (scopeType === 'OP_ZONE' && zones.data) {
    const names = zones.data
      .filter((z) => scopeIds.includes(z.id))
      .map((z) => pickLang(z as unknown as Record<string, unknown>, 'name', lang))
    if (names.length) return <>{names.join(', ')}</>
  }
  return (
    <>
      {t(`scope.${scopeType}`, { defaultValue: scopeType })}
      {scopeIds.length ? ` (${scopeIds.length})` : ''}
    </>
  )
}
