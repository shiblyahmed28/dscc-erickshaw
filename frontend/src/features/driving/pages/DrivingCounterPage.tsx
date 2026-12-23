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
import { useStaffDrivingOptions } from '../api/drivingApi'
import {
  useAttachCounterDocuments,
  useCounterDrafts,
  useCreateCounterApplication,
  useSubmitCounterApplication,
} from '../api/drivingCounterApi'
import { ADDRESS_FIELDS, PERSONAL_FIELDS } from '../fields'

/** The counter entry of a learner permit application (X6.1): the data entry operator registers
 * the applicant, fills the same form the citizen fills, attaches the papers and submits. The
 * payment is taken from the panel of X2.3, not here. */
export default function DrivingCounterPage() {
  const { t } = useTranslation('driving')
  const { t: tf } = useTranslation('files')
  const apiError = useApiError()
  const options = useStaffDrivingOptions()
  const create = useCreateCounterApplication()
  const drafts = useCounterDrafts()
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
    personal: {},
    address: {},
  })
  const [applicationId, setApplicationId] = useState('')
  const [number, setNumber] = useState('')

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
      { applicant, sections },
      {
        onSuccess: (app) => {
          setApplicationId(app.id)
          setNumber(app.application_no)
          toast.success(t('counter.created'))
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

  return (
    <div className="grid gap-4">
      <PageHeader title={t('counter.title')} subtitle={t('counter.subtitle')} />

      {!applicationId ? (
        <CounterDrafts
          rows={drafts.data}
          onResume={(row) => {
            setApplicationId(row.id)
            setNumber(row.application_no)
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

          <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
            <h2 className="m-0 text-base font-semibold">{t('counter.sections')}</h2>
            {(['personal', 'address'] as const).map((section) => (
              <div key={section} className="grid gap-2">
                <h3 className="m-0 text-sm font-semibold">{t(`application.section.${section}`)}</h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  {(section === 'personal' ? PERSONAL_FIELDS : ADDRESS_FIELDS).map((f) => (
                    <Field
                      key={f.name}
                      label={t(`application.field.${f.name}`)}
                      className={f.kind === 'long' ? 'sm:col-span-2' : ''}
                    >
                      {(id) =>
                        f.kind === 'select' ? (
                          <select
                            id={id}
                            className={selectClass}
                            value={sections[section]?.[f.name] ?? ''}
                            onChange={(e) => setSectionField(section, f.name, e.target.value)}
                          >
                            <option value="">—</option>
                            {(options.data?.blood_groups ?? []).map((b) => (
                              <option key={b} value={b}>
                                {b}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <Input
                            id={id}
                            type={f.kind}
                            className="min-h-11"
                            value={sections[section]?.[f.name] ?? ''}
                            onChange={(e) => setSectionField(section, f.name, e.target.value)}
                          />
                        )
                      }
                    </Field>
                  ))}
                </div>
              </div>
            ))}
          </section>

          <Button type="submit" className="min-h-11 justify-self-start" disabled={create.isPending}>
            {t('counter.create')}
          </Button>
        </form>
      ) : (
        <>
          <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
            <StatusChip variant="neutral">{number}</StatusChip>
            <p className="m-0 text-sm text-muted">{t('counter.payAtCounter')}</p>
          </section>

          <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
            <h2 className="m-0 text-base font-semibold">{t('counter.documents')}</h2>
            {(options.data?.required_documents ?? []).map((key) => (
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
