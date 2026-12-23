import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass } from '@/features/iam/components/fields'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { CounterDrafts } from '@/shared/components/CounterDrafts'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { FileUpload } from '@/shared/files/FileUpload'
import { useStaffGarageOptions } from '../api/garageApi'
import {
  useAttachCounterDocuments,
  useCounterDrafts,
  useCreateCounterApplication,
  useSaveCounterForm,
  useSubmitCounterApplication,
} from '../api/garageCounterApi'
import {
  asText,
  CHARGING_FIELDS,
  filled,
  GARAGE_FIELDS,
  PREMISES_FIELDS,
  REQUEST_FIELDS,
  SAFETY_FIELDS,
  type FieldDef,
} from '../fields'

/** The counter entry of a garage and charging point licence application (X7.1): the data entry
 * operator registers the applicant, takes the application fee, fills the same form the citizen
 * fills, attaches the papers and submits. The application is fee-first, so the form opens only
 * after the payment is taken from the payment panel of X2.3. */
export default function GarageCounterPage() {
  const { t } = useTranslation('garage')
  const { t: tf } = useTranslation('files')
  const apiError = useApiError()
  const options = useStaffGarageOptions()
  const create = useCreateCounterApplication()
  const drafts = useCounterDrafts()
  const saveForm = useSaveCounterForm()
  const attach = useAttachCounterDocuments()
  const submit = useSubmitCounterApplication()

  const [applicant, setApplicant] = useState({
    nid: '',
    name_bn: '',
    name_en: '',
    father_name: '',
    mother_name: '',
    date_of_birth: '',
    mobile: '',
    email: '',
  })
  const [sections, setSections] = useState<Record<string, Record<string, string>>>({
    request: {},
    premises: {},
    garage: {},
    charging: {},
    safety: {},
  })
  const [applicationId, setApplicationId] = useState('')
  const [number, setNumber] = useState('')
  const [feeDue, setFeeDue] = useState(false)

  // the server names the fields it refuses; say which (B-047)
  const failed = (e: unknown) => {
    const fields = isApiError(e) ? e.data?.fields : undefined
    const names = Array.isArray(fields)
      ? fields.map((f) =>
          t(`application.field.${String(f).split('.').pop()}`, { defaultValue: String(f) }),
        )
      : []
    toast.error(
      apiError(e),
      names.length ? { description: `${t('application.check')}: ${names.join(', ')}` } : undefined,
    )
  }
  const setApplicantField = (name: string, value: string) =>
    setApplicant((a) => ({ ...a, [name]: value }))
  const setSectionField = (section: string, name: string, value: string) =>
    setSections((s) => ({ ...s, [section]: { ...(s[section] ?? {}), [name]: value } }))

  const onCreate = (e: FormEvent) => {
    e.preventDefault()
    create.mutate(
      { applicant },
      {
        onSuccess: (app) => {
          setApplicationId(app.id)
          setNumber(app.application_no)
          setFeeDue(app.invoices.some((i) => i.status === 'UNPAID'))
          toast.success(t('counter.created'))
        },
        onError: failed,
      },
    )
  }

  const onSaveForm = () => {
    if (!applicationId) return
    const checks = ['wants_garage', 'wants_charging']
    saveForm.mutate(
      {
        applicationId,
        sections: Object.fromEntries(
          Object.entries(sections).map(([name, values]) => [
            name,
            filled(asText(values), name === 'request' ? checks : []),
          ]),
        ),
      },
      {
        onSuccess: (app) => {
          setNumber(app.application_no)
          setFeeDue(app.invoices.some((i) => i.status === 'UNPAID'))
          toast.success(t('counter.formSaved'))
        },
        onError: failed,
      },
    )
  }

  const onSubmit = () => {
    if (!applicationId) return
    submit.mutate(applicationId, {
      onSuccess: () => toast.success(t('counter.submitted')),
      onError: failed,
    })
  }

  const onUploaded = (key: string, fileId: string) => {
    if (!applicationId) return
    attach.mutate(
      { applicationId, documents: { [key]: [fileId] } },
      { onSuccess: () => toast.success(tf('uploaded')), onError: failed },
    )
  }

  const chargerTypes = options.data?.charger_types ?? []
  const ownershipBases = options.data?.ownership_bases ?? []
  // the papers each tick asks for: the charging station's own only when it is ticked
  const wantsCharging = sections.request?.wants_charging === 'true'
  const documents = wantsCharging
    ? (options.data?.documents_of_wants.wants_charging ?? options.data?.required_documents ?? [])
    : (options.data?.documents_of_wants.wants_garage ?? options.data?.required_documents ?? [])

  const sectionFields: { name: string; fields: FieldDef[] }[] = [
    { name: 'request', fields: REQUEST_FIELDS },
    { name: 'premises', fields: PREMISES_FIELDS },
    { name: 'garage', fields: GARAGE_FIELDS },
    { name: 'charging', fields: CHARGING_FIELDS },
    { name: 'safety', fields: SAFETY_FIELDS },
  ]

  const inputs = (name: string, fields: FieldDef[]) =>
    fields.map((f) => {
      const label = t(`application.field.${f.name}`)
      if (f.kind === 'check') {
        return (
          <label key={f.name} className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-5"
              checked={sections[name]?.[f.name] === 'true'}
              onChange={(e) => setSectionField(name, f.name, e.target.checked ? 'true' : 'false')}
            />
            {label}
          </label>
        )
      }
      if (f.kind === 'select') {
        const opts = f.name === 'charger_type' ? chargerTypes : ownershipBases
        return (
          <Field key={f.name} label={label}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={sections[name]?.[f.name] ?? ''}
                onChange={(e) => setSectionField(name, f.name, e.target.value)}
              >
                <option value="">{t('application.choose')}</option>
                {opts.map((o) => (
                  <option key={o} value={o}>
                    {t(`options.${o}`, { defaultValue: o })}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )
      }
      return (
        <Field
          key={f.name}
          label={f.optional ? `${label} (${t('application.optional')})` : label}
          className={f.kind === 'long' ? 'sm:col-span-2' : ''}
        >
          {(id) => (
            <Input
              id={id}
              className="min-h-11"
              type={f.kind === 'decimal' || f.kind === 'number' ? 'number' : f.kind}
              step={f.kind === 'decimal' ? '0.01' : undefined}
              min={f.kind === 'number' || f.kind === 'decimal' ? 0 : undefined}
              value={sections[name]?.[f.name] ?? ''}
              onChange={(e) => setSectionField(name, f.name, e.target.value)}
            />
          )}
        </Field>
      )
    })

  return (
    <div className="grid gap-4">
      <PageHeader title={t('counter.title')} subtitle={t('counter.subtitle')} />

      {!applicationId ? (
        <CounterDrafts
          rows={drafts.data}
          onResume={(row) => {
            setApplicationId(row.id)
            setNumber(row.application_no)
            setFeeDue(row.invoices.some((i) => i.status === 'UNPAID'))
            setSections((s) => ({
              ...s,
              ...Object.fromEntries(
                Object.entries(row.sections).map(([name, values]) => [
                  name,
                  Object.fromEntries(Object.entries(values).map(([k, v]) => [k, String(v)])),
                ]),
              ),
            }))
          }}
        />
      ) : null}

      {!applicationId ? (
        <form
          noValidate
          className="grid gap-4"
          onSubmit={onCreate}
          aria-label={t('counter.applicant')}
        >
          <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
            <h2 className="m-0 text-base font-semibold">{t('counter.applicant')}</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={t('counter.nid')}>
                {(id) => (
                  <Input
                    id={id}
                    className="min-h-11"
                    autoComplete="off"
                    value={applicant.nid}
                    onChange={(e) => setApplicantField('nid', e.target.value)}
                  />
                )}
              </Field>
              <Field label={t('counter.dateOfBirth')}>
                {(id) => (
                  <Input
                    id={id}
                    type="date"
                    className="min-h-11"
                    value={applicant.date_of_birth}
                    onChange={(e) => setApplicantField('date_of_birth', e.target.value)}
                  />
                )}
              </Field>
              <Field label={t('counter.nameBn')}>
                {(id) => (
                  <Input
                    id={id}
                    className="min-h-11"
                    value={applicant.name_bn}
                    onChange={(e) => setApplicantField('name_bn', e.target.value)}
                  />
                )}
              </Field>
              <Field label={t('counter.nameEn')}>
                {(id) => (
                  <Input
                    id={id}
                    className="min-h-11"
                    value={applicant.name_en}
                    onChange={(e) => setApplicantField('name_en', e.target.value)}
                  />
                )}
              </Field>
              <Field label={t('counter.fatherName')}>
                {(id) => (
                  <Input
                    id={id}
                    className="min-h-11"
                    value={applicant.father_name}
                    onChange={(e) => setApplicantField('father_name', e.target.value)}
                  />
                )}
              </Field>
              <Field label={t('counter.motherName')}>
                {(id) => (
                  <Input
                    id={id}
                    className="min-h-11"
                    value={applicant.mother_name}
                    onChange={(e) => setApplicantField('mother_name', e.target.value)}
                  />
                )}
              </Field>
              <Field label={t('counter.mobile')}>
                {(id) => (
                  <Input
                    id={id}
                    type="tel"
                    className="min-h-11"
                    value={applicant.mobile}
                    onChange={(e) => setApplicantField('mobile', e.target.value)}
                  />
                )}
              </Field>
              <Field label={t('counter.email')}>
                {(id) => (
                  <Input
                    id={id}
                    type="email"
                    className="min-h-11"
                    value={applicant.email}
                    onChange={(e) => setApplicantField('email', e.target.value)}
                  />
                )}
              </Field>
            </div>
          </section>

          <Button type="submit" className="min-h-11 justify-self-start" disabled={create.isPending}>
            {t('counter.create')}
          </Button>
        </form>
      ) : (
        <>
          <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
            <StatusChip variant="neutral">{number || t('counter.feeDue')}</StatusChip>
            <p className="m-0 text-sm text-muted">
              {feeDue ? t('counter.payAtCounter') : t('counter.feePaid')}
            </p>
          </section>

          <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
            <h2 className="m-0 text-base font-semibold">{t('counter.sections')}</h2>
            {sectionFields.map(({ name, fields }) => (
              <div key={name} className="grid gap-2">
                <h3 className="m-0 text-sm font-semibold">{t(`application.section.${name}`)}</h3>
                <div className="grid gap-3 sm:grid-cols-2">{inputs(name, fields)}</div>
              </div>
            ))}
            <Button
              className="min-h-11 justify-self-start"
              disabled={saveForm.isPending}
              onClick={onSaveForm}
            >
              {t('counter.saveForm')}
            </Button>
          </section>

          <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
            <h2 className="m-0 text-base font-semibold">{t('counter.documents')}</h2>
            {documents.map((key) => (
              <div key={key} className="grid gap-1">
                <span className="font-semibold">{t(`document.${key}`)}</span>
                <FileUpload
                  purpose="APPLICATION_DOC"
                  disabled={attach.isPending}
                  onUploaded={(file) => onUploaded(key, file.id)}
                />
              </div>
            ))}
            <Button
              className="min-h-11 justify-self-start"
              disabled={submit.isPending}
              onClick={onSubmit}
            >
              {t('counter.submit')}
            </Button>
          </section>
        </>
      )}
    </div>
  )
}
