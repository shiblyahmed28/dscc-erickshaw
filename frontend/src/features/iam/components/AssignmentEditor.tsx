import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import { pickLang } from '@/shared/i18n/format'
import {
  assignmentError,
  SCOPE_TYPES,
  type AssignmentDraft,
  type Office,
  type Role,
  type ScopeType,
} from '../types'
import { Field, selectClass, TextField } from './fields'
import { ScopePicker } from './ScopePicker'

interface Props {
  value: AssignmentDraft
  onChange: (next: AssignmentDraft) => void
  roles: Role[]
  offices: Office[]
  /** Show validation messages (after the first submit attempt). */
  showErrors?: boolean
  onRemove?: () => void
}

/** One role + scope + validity row. Choosing a role pre-fills its default zones (X10.1), which
 * the administrator may narrow or change. */
export function AssignmentEditor({ value, onChange, roles, offices, showErrors, onRemove }: Props) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const error = showErrors ? assignmentError(value) : null
  const set = (patch: Partial<AssignmentDraft>) => onChange({ ...value, ...patch })
  const name = (o: object) => pickLang(o as Record<string, unknown>, 'name', lang)

  const pickRole = (roleId: string) => {
    const role = roles.find((r) => r.id === roleId)
    const type = role?.default_scope_type as ScopeType | undefined
    if (role && type && SCOPE_TYPES.includes(type))
      set({ role_id: roleId, scope_type: type, scope_ids: [...(role.default_scope_ids ?? [])] })
    else set({ role_id: roleId })
  }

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
              onChange={(e) => pickRole(e.target.value)}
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
        <ScopePicker
          scopeType={value.scope_type}
          scopeIds={value.scope_ids}
          offices={offices}
          onChange={(next) => set(next)}
        />
      </div>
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
