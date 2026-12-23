import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useOffices } from '@/features/iam/api/iamApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { AddressFields } from '@/features/geo/address/AddressFields'
import {
  addressProblems,
  readAddress,
  sameAddress,
  writeAddress,
  type AddressValue,
} from '@/features/geo/address/address'
import { Button } from '@/shared/components/ui/button'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { ProfileBody, StaffProfile } from '../types'

interface Props {
  profile: StaffProfile
  /** Admin form: also the fields only ``staff.manage_profiles`` may change. */
  admin: boolean
  busy: boolean
  error: string | null
  onSubmit: (changes: ProfileBody) => void
}

const SELF = ['phone', 'email', 'emergency_contact_name', 'emergency_contact_phone'] as const
const ADMIN = [
  'employee_id',
  'joining_date',
  'blood_group',
  'designation_bn',
  'designation_en',
] as const

const toAddress = (p: StaffProfile): AddressValue =>
  readAddress(p as unknown as Record<string, unknown>, 'present')

/** The staff profile form. Staff change contact, address and emergency contact; the admin also
 * changes employee ID, joining date, blood group, designation, office and the optional NID (the
 * server enforces the same split). */
export function StaffProfileForm({ profile, admin, busy, error, onSubmit }: Props) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  // only the admin's form lists offices; staff editing their own profile may not read them (403)
  const offices = useOffices(admin)
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      [...SELF, ...ADMIN].map((k) => [k, String(profile[k as keyof StaffProfile] ?? '')]),
    ),
  )
  const [office, setOffice] = useState(profile.posting_office?.id ?? '')
  const [nid, setNid] = useState('')
  const [address, setAddress] = useState<AddressValue>(() => toAddress(profile))
  const [problems, setProblems] = useState<string[]>([])
  const set = (k: string, v: string) => setValues((s) => ({ ...s, [k]: v }))

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const found = sameAddress(address, toAddress(profile))
      ? []
      : addressProblems(address, { inside: false })
    setProblems(found)
    if (found.length > 0) return
    const changes: ProfileBody = {}
    for (const k of admin ? [...SELF, ...ADMIN] : SELF) {
      if (values[k] !== String(profile[k as keyof StaffProfile] ?? ''))
        changes[k] = k === 'joining_date' && values[k] === '' ? null : (values[k] ?? '')
    }
    if (admin && office !== (profile.posting_office?.id ?? ''))
      changes.posting_office_id = office || null
    if (admin && nid.trim()) changes.nid = nid.trim()
    if (!sameAddress(address, toAddress(profile)))
      Object.assign(changes, {
        ...writeAddress('present', address, false),
        present_ward: address.ward,
      })
    if (Object.keys(changes).length > 0) onSubmit(changes)
  }

  const text = (k: string, label: string, extra: Record<string, unknown> = {}) => (
    <TextField
      label={label}
      value={values[k] ?? ''}
      onChange={(e) => set(k, e.target.value)}
      {...extra}
    />
  )
  const readOnly = (label: string, value: string) => (
    <div className="grid content-start gap-1">
      <span className="text-sm font-medium">{label}</span>
      <span className="flex min-h-11 items-center text-muted">{value || '—'}</span>
    </div>
  )
  const fixed = !admin

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">{t('staff.contact')}</legend>
        {text('phone', t('form.phone'), { inputMode: 'tel', dir: 'ltr' })}
        {text('email', t('form.email'), { type: 'email', dir: 'ltr', hint: t('staff.emailHint') })}
        {text('emergency_contact_name', t('staff.emergencyName'))}
        {text('emergency_contact_phone', t('staff.emergencyPhone'), {
          inputMode: 'tel',
          dir: 'ltr',
        })}
        <AddressFields
          legend={t('staff.address')}
          value={address}
          onChange={setAddress}
          problems={problems}
        />
      </fieldset>

      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">{t('staff.official')}</legend>
        {fixed ? (
          <p className="m-0 text-sm text-muted sm:col-span-2">{t('staff.adminOnly')}</p>
        ) : null}
        {fixed
          ? readOnly(t('staff.employeeId'), values.employee_id ?? '')
          : text('employee_id', t('staff.employeeId'))}
        {fixed
          ? readOnly(t('staff.joiningDate'), values.joining_date ?? '')
          : text('joining_date', t('staff.joiningDate'), { type: 'date' })}
        {fixed
          ? readOnly(t('staff.bloodGroup'), values.blood_group ?? '')
          : text('blood_group', t('staff.bloodGroup'), { maxLength: 3 })}
        {fixed
          ? readOnly(t('form.designationBn'), values.designation_bn ?? '')
          : text('designation_bn', t('form.designationBn'))}
        {fixed
          ? readOnly(t('form.designationEn'), values.designation_en ?? '')
          : text('designation_en', t('form.designationEn'))}
        {fixed ? (
          readOnly(
            t('form.office'),
            profile.posting_office
              ? pickLang(profile.posting_office as unknown as Record<string, unknown>, 'name', lang)
              : '',
          )
        ) : (
          <Field label={t('form.office')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={office}
                onChange={(e) => setOffice(e.target.value)}
              >
                <option value="">—</option>
                {(offices.data ?? []).map((o) => (
                  <option key={o.id} value={o.id}>
                    {pickLang(o as unknown as Record<string, unknown>, 'name', lang)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )}
        {readOnly(t('staff.nid'), profile.nid)}
        {admin ? (
          <TextField
            label={t('staff.nidSet')}
            value={nid}
            onChange={(e) => setNid(e.target.value)}
            inputMode="numeric"
            dir="ltr"
            autoComplete="off"
          />
        ) : null}
      </fieldset>

      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <Button type="submit" className="min-h-12 justify-self-start" disabled={busy}>
        {t('form.save')}
      </Button>
    </form>
  )
}
