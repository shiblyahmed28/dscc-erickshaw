import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  assignmentBody,
  assignmentError,
  EMPTY_ASSIGNMENT,
  type AssignmentDraft,
  type Office,
  type Organisation,
  type Role,
  roleFits,
} from '../types'
import { BLANK, userSchema, type UserFormValues } from '../userSchema'
import type { UserCreateBody, UserProfileBody } from '../api/iamApi'
import { AssignmentEditor } from './AssignmentEditor'
import { Field, selectClass, TextField } from './fields'

interface Props {
  mode: 'create' | 'edit'
  defaults?: Partial<UserFormValues>
  roles: Role[]
  offices: Office[]
  /** Organisations the actor may add users to (one for an organisation admin). */
  organisations?: Organisation[]
  busy?: boolean
  onSubmitCreate?: (body: UserCreateBody) => void
  onSubmitEdit?: (body: UserProfileBody) => void
  onCancel?: () => void
}

/** Create (profile + roles + first sign-in) or edit (profile only) a staff user. */
export function UserForm({
  mode,
  defaults,
  roles,
  offices,
  organisations = [],
  busy,
  onSubmitCreate,
  onSubmitEdit,
  onCancel,
}: Props) {
  const { t } = useTranslation('iam')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const create = mode === 'create'
  const [assignments, setAssignments] = useState<AssignmentDraft[]>([])
  const [showRoleErrors, setShowRoleErrors] = useState(false)
  const [customPassword, setCustomPassword] = useState(false)
  const {
    register,
    handleSubmit,
    control,
    formState: { errors },
  } = useForm<UserFormValues>({
    resolver: zodResolver(userSchema),
    // with a choice of organisations the City Corporation's is preselected: the server uses
    // the administrator's own when none is sent, and the form must say so
    defaultValues: {
      ...BLANK,
      organisation_id: organisations.find((o) => o.kind === 'DSCC')?.id ?? '',
      ...defaults,
    },
  })
  const passwordMode = useWatch({ control, name: 'password_mode' })
  const organisationId = useWatch({ control, name: 'organisation_id' })
  // users can join an organisation that has staff; the roles offered are the ones that fit it
  const joinable = organisations.filter(
    (o) => o.is_active && o.kind !== 'CITIZEN' && o.kind !== 'TREASURY',
  )
  const chosenOrg =
    joinable.find((o) => o.id === organisationId) ??
    (joinable.length === 1 ? joinable[0] : undefined)
  const rolesForOrg = chosenOrg
    ? roles.filter((r) => roleFits(r.organisation_kind, chosenOrg.kind))
    : roles
  const err = (key: keyof UserFormValues) => {
    const m = errors[key]?.message
    return m ? t(`validation.${m}`, { defaultValue: m }) : undefined
  }

  const submit = handleSubmit((v) => {
    const profile = {
      full_name_bn: v.full_name_bn,
      full_name_en: v.full_name_en,
      phone: v.phone,
      job_role: v.job_role,
      designation_bn: v.designation_bn,
      designation_en: v.designation_en,
      rank_bn: v.rank_bn,
      rank_en: v.rank_en,
      posting_office_id: v.posting_office_id || null,
    }
    if (!create) {
      onSubmitEdit?.(profile)
      return
    }
    setShowRoleErrors(true)
    if (assignments.some((a) => assignmentError(a) !== null)) return
    onSubmitCreate?.({
      ...profile,
      email: v.email,
      organisation_id: chosenOrg?.id ?? null,
      roles: assignments.map(assignmentBody),
      password_mode: v.password_mode,
      ...(v.password_mode === 'temporary' && customPassword && v.temporary_password
        ? { temporary_password: v.temporary_password }
        : {}),
    })
  })

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="grid gap-4">
      <div className="grid gap-3 sm:grid-cols-2">
        {create ? (
          <TextField
            label={t('form.email')}
            type="email"
            autoComplete="off"
            error={err('email')}
            {...register('email')}
            className="sm:col-span-2"
          />
        ) : null}
        <TextField
          label={t('form.fullNameBn')}
          error={err('full_name_bn')}
          {...register('full_name_bn')}
        />
        <TextField
          label={t('form.fullNameEn')}
          error={err('full_name_en')}
          {...register('full_name_en')}
        />
        <TextField
          label={t('form.phone')}
          inputMode="tel"
          error={err('phone')}
          {...register('phone')}
        />
        <TextField label={t('form.jobRole')} error={err('job_role')} {...register('job_role')} />
        <TextField label={t('form.designationBn')} {...register('designation_bn')} />
        <TextField label={t('form.designationEn')} {...register('designation_en')} />
        <TextField label={t('form.rankBn')} {...register('rank_bn')} />
        <TextField label={t('form.rankEn')} {...register('rank_en')} />
        {create && joinable.length > 1 ? (
          <Field label={t('form.organisation')} className="sm:col-span-2">
            {(id) => (
              <select id={id} className={selectClass} {...register('organisation_id')}>
                <option value="">{t('form.selectOrganisation')}</option>
                {joinable.map((o) => (
                  <option key={o.id} value={o.id}>
                    {pickLang(o as unknown as Record<string, unknown>, 'name', lang)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        ) : null}
        <Field label={t('form.office')} className="sm:col-span-2">
          {(id) => (
            <select id={id} className={selectClass} {...register('posting_office_id')}>
              <option value="">{t('form.noOffice')}</option>
              {offices
                .filter((o) => o.is_active)
                .map((o) => (
                  <option key={o.id} value={o.id}>
                    {pickLang(o as unknown as Record<string, unknown>, 'name', lang)}
                  </option>
                ))}
            </select>
          )}
        </Field>
      </div>

      {create ? (
        <>
          <section className="grid gap-3">
            <h3 className="m-0 text-base font-semibold">{t('form.roles')}</h3>
            {assignments.length === 0 ? (
              <p className="m-0 text-sm text-muted">{t('form.noRoles')}</p>
            ) : null}
            {assignments.map((a, i) => (
              <AssignmentEditor
                key={i}
                value={a}
                roles={rolesForOrg}
                offices={offices}
                showErrors={showRoleErrors}
                onChange={(next) => setAssignments(assignments.map((x, j) => (j === i ? next : x)))}
                onRemove={() => setAssignments(assignments.filter((_, j) => j !== i))}
              />
            ))}
            <div>
              <Button
                type="button"
                variant="outline"
                onClick={() => setAssignments([...assignments, { ...EMPTY_ASSIGNMENT }])}
              >
                {t('form.addRole')}
              </Button>
            </div>
          </section>

          <fieldset className="grid gap-2 rounded-lg border border-line p-3">
            <legend className="px-1 font-semibold">{t('form.passwordMode')}</legend>
            <label className="flex items-start gap-2">
              <input type="radio" value="temporary" {...register('password_mode')} />
              <span>
                <span className="font-medium">{t('form.modeTemporary')}</span>
                <span className="block text-[12.5px] text-muted">
                  {t('form.modeTemporaryHint')}
                </span>
              </span>
            </label>
            <label className="flex items-start gap-2">
              <input type="radio" value="email_link" {...register('password_mode')} />
              <span>
                <span className="font-medium">{t('form.modeEmailLink')}</span>
                <span className="block text-[12.5px] text-muted">
                  {t('form.modeEmailLinkHint')}
                </span>
              </span>
            </label>
            {passwordMode === 'temporary' ? (
              <div className="grid gap-2 pl-6">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={customPassword}
                    onChange={(e) => setCustomPassword(e.target.checked)}
                  />
                  {t('form.customPassword')}
                </label>
                {customPassword ? (
                  <TextField
                    label={t('form.customPassword')}
                    type="password"
                    autoComplete="new-password"
                    hint={t('form.customPasswordHint')}
                    {...register('temporary_password')}
                  />
                ) : null}
              </div>
            ) : null}
          </fieldset>
        </>
      ) : null}

      <div className="flex gap-2">
        <Button type="submit" disabled={busy}>
          {busy ? t('form.saving') : create ? t('form.create') : t('form.save')}
        </Button>
        {onCancel ? (
          <Button type="button" variant="ghost" onClick={onCancel}>
            {tc('action.cancel')}
          </Button>
        ) : null}
      </div>
    </form>
  )
}
