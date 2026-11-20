import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { useWards, useZones } from '@/features/geo/api/geoApi'
import { useLang } from '@/shared/i18n/useLang'
import { pickLang } from '@/shared/i18n/format'
import {
  assignmentError,
  type AssignmentDraft,
  type Office,
  type Role,
  type ScopeType,
} from '../types'
import { Field, selectClass, TextField } from './fields'

const SCOPES: ScopeType[] = ['ALL', 'OP_ZONE', 'WARD', 'OFFICE']

interface Props {
  value: AssignmentDraft
  onChange: (next: AssignmentDraft) => void
  roles: Role[]
  offices: Office[]
  /** Show validation messages (after the first submit attempt). */
  showErrors?: boolean
  onRemove?: () => void
}

/** One role + scope + validity row. Zone and ward pickers wait for the geography data (P1.3). */
export function AssignmentEditor({ value, onChange, roles, offices, showErrors, onRemove }: Props) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const error = showErrors ? assignmentError(value) : null
  const set = (patch: Partial<AssignmentDraft>) => onChange({ ...value, ...patch })
  const zones = useZones(value.scope_type === 'OP_ZONE')
  const wards = useWards(value.scope_type === 'WARD')
  const name = (o: object) => pickLang(o as Record<string, unknown>, 'name', lang)

  const toggleId = (id: string) =>
    set({
      scope_ids: value.scope_ids.includes(id)
        ? value.scope_ids.filter((x) => x !== id)
        : [...value.scope_ids, id],
    })

  return (
    <fieldset className="grid gap-3 rounded-lg border border-line p-3">
      <legend className="sr-only">{t('form.role')}</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={t('form.role')} error={error === 'role' ? t('validation.role') : undefined}>
          {(id, describedBy) => (
            <select
              id={id}
              aria-describedby={describedBy}
              className={selectClass}
              value={value.role_id}
              onChange={(e) => set({ role_id: e.target.value })}
            >
              <option value="">{t('form.selectRole')}</option>
              {roles
                .filter((r) => r.is_active)
                .map((r) => (
                  <option key={r.id} value={r.id}>
                    {name(r)}
                  </option>
                ))}
            </select>
          )}
        </Field>
        <Field label={t('form.scopeType')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={value.scope_type}
              onChange={(e) => set({ scope_type: e.target.value as ScopeType, scope_ids: [] })}
            >
              {SCOPES.map((s) => (
                <option key={s} value={s}>
                  {t(`scope.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
      </div>

      {value.scope_type === 'OFFICE' ? (
        <div role="group" aria-label={t('form.scopeIds')} className="grid gap-1">
          {offices.map((o) => (
            <label key={o.id} className="flex min-h-9 items-center gap-2">
              <input
                type="checkbox"
                checked={value.scope_ids.includes(o.id)}
                onChange={() => toggleId(o.id)}
              />
              <span>{name(o)}</span>
            </label>
          ))}
        </div>
      ) : null}
      {value.scope_type === 'OP_ZONE' ? (
        <div role="group" aria-label={t('form.scopeIds')} className="grid gap-1">
          {(zones.data ?? []).map((z) => (
            <label key={z.id} className="flex min-h-9 items-center gap-2">
              <input
                type="checkbox"
                checked={value.scope_ids.includes(z.id)}
                onChange={() => toggleId(z.id)}
              />
              <ZoneSwatch colour={z.colour_hex} code={z.area_code_bn} className="size-6 text-xs" />
              <span>{name(z)}</span>
            </label>
          ))}
        </div>
      ) : null}
      {value.scope_type === 'WARD' ? (
        <div className="grid gap-1">
          <div
            role="group"
            aria-label={t('form.scopeIds')}
            className="grid max-h-48 gap-1 overflow-y-auto"
          >
            {(wards.data ?? []).map((w) => (
              <label key={w.id} className="flex min-h-9 items-center gap-2">
                <input
                  type="checkbox"
                  checked={value.scope_ids.includes(w.id)}
                  onChange={() => toggleId(w.id)}
                />
                <span>{name(w)}</span>
                <span className="text-[12.5px] text-muted">{w.op_zone_code}</span>
              </label>
            ))}
          </div>
        </div>
      ) : null}
      {error === 'scopeIds' ? (
        <p role="alert" className="m-0 text-[12.5px] text-bad">
          {t('validation.scopeIds')}
        </p>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={t('form.validFrom')}
          type="date"
          value={value.valid_from}
          onChange={(e) => set({ valid_from: e.target.value })}
        />
        <TextField
          label={t('form.validTo')}
          type="date"
          value={value.valid_to}
          error={error === 'period' ? t('validation.period') : undefined}
          onChange={(e) => set({ valid_to: e.target.value })}
        />
      </div>
      {onRemove ? (
        <div>
          <Button type="button" variant="ghost" size="sm" onClick={onRemove}>
            {t('form.removeRow')}
          </Button>
        </div>
      ) : null}
    </fieldset>
  )
}
