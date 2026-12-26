import { useState, type FormEvent } from 'react'
import { CitizenStyleSwitch } from '@/shared/style/CitizenStyleSwitch'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useNavigate } from 'react-router'
import { PersonForm } from '@/features/person/components/PersonForm'
import { AddressFields } from '@/features/geo/address/AddressFields'
import {
  addressProblems,
  readAddress,
  sameAddress,
  writeAddress,
  type AddressValue,
} from '@/features/geo/address/address'
import { nidState } from '@/features/person/lib/nid'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { NidInput } from '@/shared/components/NidInput'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { useCitizenMe, useLinkProfile, useUpdateProfile, type ProfileBody } from '../api/citizenApi'
import type { CitizenMe, CitizenProfile } from '../types'

/** First visit: the NID, then the person form. Not found → created; found → linked by date of birth. */
function Setup() {
  const { t } = useTranslation('citizen')
  const { t: tp } = useTranslation('person')
  const apiError = useApiError()
  const navigate = useNavigate()
  const link = useLinkProfile()
  const me = useCitizenMe()
  const [nid, setNid] = useState('')
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const valid = nidState(nid).state === 'valid'

  return (
    <div className="grid gap-4">
      <PageHeader title={t('profile.setupTitle')} subtitle={t('profile.setupHint')} />
      <div className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <NidInput
          label={tp('nid.label')}
          value={nid}
          onValueChange={(v) => {
            setNid(v)
            setReady(false)
          }}
        />
        <p className="m-0 text-[12.5px] text-muted">{t('profile.nidKept')}</p>
        {!ready ? (
          <Button className="min-h-11" disabled={!valid} onClick={() => setReady(true)}>
            {t('profile.continue')}
          </Button>
        ) : null}
      </div>
      {ready ? (
        <PersonForm
          mode="create"
          embedded
          requireAddress
          // the name given at sign-up; it can be corrected here
          prefill={{
            name_bn: me.data?.full_name_bn ?? '',
            name_en: (me.data?.full_name_en ?? '').toUpperCase(),
            // the server adds the account's own contacts when they are left empty; show the e-mail
            email: me.data?.email.endsWith('.invalid') ? '' : (me.data?.email ?? ''),
          }}
          submitLabel={t('profile.save')}
          submitting={link.isPending}
          error={error}
          onCancel={() => setReady(false)}
          onSubmit={(r) => {
            setError(null)
            link
              .mutateAsync({ ...(r.body as ProfileBody), nid })
              .then(() => {
                toast.success(t('profile.saved'))
                void navigate('/home')
              })
              .catch((e: unknown) => setError(apiError(e)))
          }}
        />
      ) : null}
    </div>
  )
}

const IDENTITY = ['name_bn', 'name_en', 'father_name', 'mother_name', 'date_of_birth'] as const
const CONTACT = ['mobile', 'email', 'occupation', 'education', 'education_other'] as const
// Schedule I item 9
const EDUCATION = [
  'NONE',
  'PSC',
  'JSC',
  'SSC',
  'HSC',
  'DIPLOMA',
  'HONOURS',
  'MASTERS',
  'PHD',
  'OTHER',
]

function Edit({ me, profile }: { me: CitizenMe; profile: CitizenProfile }) {
  const { t } = useTranslation('citizen')
  const { t: tp } = useTranslation('person')
  const apiError = useApiError()
  const update = useUpdateProfile()
  const [form, setForm] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      [...IDENTITY, ...CONTACT, 'gender'].map((k) => [
        k,
        String(profile[k as keyof CitizenProfile] ?? ''),
      ]),
    ),
  )
  const [error, setError] = useState<string | null>(null)
  const saved = {
    present: readAddress(profile as unknown as Record<string, unknown>, 'present'),
    permanent: readAddress(profile as unknown as Record<string, unknown>, 'permanent'),
  }
  const [present, setPresent] = useState<AddressValue>(saved.present)
  const [permanent, setPermanent] = useState<AddressValue>(saved.permanent)
  const [problems, setProblems] = useState<{ present: string[]; permanent: string[] }>({
    present: [],
    permanent: [],
  })
  const locked = me.identity_locked
  const set = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }))

  const submit = (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    const changed = Object.fromEntries(
      Object.entries(form).filter(
        ([k, v]) => v !== String(profile[k as keyof CitizenProfile] ?? ''),
      ),
    ) as ProfileBody
    const found = {
      // an unchanged present address is not re-checked: only a change (or a first entry) is
      present: sameAddress(present, saved.present)
        ? []
        : addressProblems(present, { inside: true }),
      permanent: addressProblems(permanent, { inside: false }),
    }
    setProblems(found)
    if (found.present.length > 0 || found.permanent.length > 0) return
    if (!sameAddress(present, saved.present))
      Object.assign(changed, writeAddress('present', present, false))
    if (!sameAddress(permanent, saved.permanent))
      Object.assign(changed, writeAddress('permanent', permanent, true))
    if (Object.keys(changed).length === 0) return
    update
      .mutateAsync(changed)
      .then(() => toast.success(t('profile.saved')))
      .catch((err: unknown) => setError(apiError(err)))
  }
  const text = (k: string, label: string, extra: Record<string, unknown> = {}) => (
    <TextField
      label={label}
      value={form[k] ?? ''}
      onChange={(e) => set(k, e.target.value)}
      {...extra}
    />
  )

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span dir="ltr" className="font-mono">
          {profile.nid}
        </span>
        <StatusChip variant={me.link_verified ? 'good' : 'warning'}>
          {me.link_verified ? t('profile.verified') : t('profile.notVerified')}
        </StatusChip>
      </div>
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <legend className="px-1 text-sm font-semibold">{t('profile.identity')}</legend>
        {locked ? <p className="m-0 text-sm text-muted">{t('profile.locked')}</p> : null}
        {text('name_bn', tp('form.nameBn'), { disabled: locked })}
        {text('name_en', tp('form.nameEn'), { disabled: locked })}
        {text('father_name', tp('form.father'), { disabled: locked })}
        {text('mother_name', tp('form.mother'), { disabled: locked })}
        {text('date_of_birth', tp('form.dob'), { type: 'date', disabled: locked })}
        <Field label={tp('form.gender')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              disabled={locked}
              value={form.gender}
              onChange={(e) => set('gender', e.target.value)}
            >
              {['MALE', 'FEMALE', 'THIRD_GENDER'].map((g) => (
                <option key={g} value={g}>
                  {tp(`gender.${g}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
      </fieldset>
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <legend className="px-1 text-sm font-semibold">{t('profile.contact')}</legend>
        {text('mobile', tp('form.mobile'), { inputMode: 'tel' })}
        {text('email', tp('form.email'), { type: 'email' })}
        <Field label={tp('form.education')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={form.education ?? 'NONE'}
              onChange={(e) => set('education', e.target.value)}
            >
              {EDUCATION.map((o) => (
                <option key={o} value={o}>
                  {tp(`education.${o}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        {form.education === 'OTHER' ? text('education_other', tp('form.educationOther')) : null}
        {text('occupation', tp('form.occupation'))}
      </fieldset>
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <legend className="px-1 text-sm font-semibold">{tp('form.address')}</legend>
        <AddressFields
          legend={tp('form.presentAddress')}
          value={present}
          onChange={setPresent}
          required
          problems={problems.present}
        />
        <AddressFields
          legend={tp('form.permanentAddress')}
          value={permanent}
          onChange={setPermanent}
          allowOutside
          problems={problems.permanent}
        />
      </fieldset>
      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <Button type="submit" className="min-h-12" disabled={update.isPending}>
        {t('profile.save')}
      </Button>
    </form>
  )
}

export default function ProfilePage() {
  const { t } = useTranslation('citizen')
  const apiError = useApiError()
  const me = useCitizenMe()
  if (me.isLoading) return <LoadingState />
  if (me.isError || !me.data)
    return <ErrorState message={apiError(me.error)} onRetry={() => void me.refetch()} />
  if (!me.data.profile) return <Setup />
  return (
    <div className="grid gap-4">
      <PageHeader title={t('profile.title')} />
      <Edit me={me.data} profile={me.data.profile} />
      <CitizenStyleSwitch />
    </div>
  )
}
