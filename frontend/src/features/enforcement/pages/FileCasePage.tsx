import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { Field, TextField, selectClass } from '@/features/iam/components/fields'
import { newRequestId } from '@/shared/api/client'
import { isApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type CasePerson,
  type CasePreview,
  type EnforcementCase,
  type SubjectType,
  useCaseOptions,
  useCasePreview,
  useFileCases,
  useSubjectSearch,
} from '../api/enforcementApi'

const SUBJECTS: SubjectType[] = ['VEHICLE', 'DRIVER', 'OWNER', 'DRIVING_LICENCE']

/** Now, as a `datetime-local` value in the officer's own clock. */
function localNow(): string {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

function Search() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const [, setParams] = useSearchParams()
  const [q, setQ] = useState('')
  const [byNid, setByNid] = useState(false)
  const search = useSubjectSearch()
  const submit = (e: FormEvent) => {
    e.preventDefault()
    search.mutate({ q, byNid }, { onError: (error) => toast.error(apiError(error)) })
  }
  return (
    <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <TextField
          className="min-w-56 flex-1"
          label={byNid ? t('enforcement.file.nid') : t('enforcement.file.search')}
          value={q}
          autoComplete="off"
          inputMode={byNid ? 'numeric' : 'text'}
          onChange={(e) => setQ(e.target.value)}
        />
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="h-5 w-5"
            checked={byNid}
            onChange={(e) => {
              setByNid(e.target.checked)
              search.reset()
            }}
          />
          {t('enforcement.file.byNid')}
        </label>
        <Button type="submit" className="min-h-11" disabled={search.isPending || !q.trim()}>
          {t('enforcement.file.find')}
        </Button>
      </form>
      {search.data ? (
        search.data.results.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('enforcement.file.nothing')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('enforcement.file.results')}>
            {search.data.results.map((hit) => (
              <li key={`${hit.subject_type}-${hit.subject_id}`}>
                <Button
                  variant="outline"
                  className="h-auto min-h-11 w-full justify-start gap-3 text-start"
                  onClick={() => setParams({ subject: hit.subject_type, id: hit.subject_id })}
                >
                  <span className="text-xs text-muted">
                    {t(`enforcement.subjects.${hit.subject_type}`)}
                  </span>
                  <strong>{hit.label[lang]}</strong>
                  <span className="text-xs text-muted">{hit.detail}</span>
                </Button>
              </li>
            ))}
          </ul>
        )
      ) : (
        <p className="m-0 text-sm text-muted">{t('enforcement.file.searchHelp')}</p>
      )}
    </section>
  )
}

function Person({ title, person }: { title: string; person: CasePerson }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  return (
    <div className="grid gap-1">
      <p className="m-0 text-xs text-muted">{title}</p>
      <p className="m-0 font-semibold">
        {lang === 'bn' ? person.name_bn : person.name_en || person.name_bn}
      </p>
      <p className="m-0 text-sm">
        {t('enforcement.file.nid')}: <span className="font-mono">{person.nid || '—'}</span> ·{' '}
        {t('enforcement.file.mobile')}: {person.mobile || '—'}
      </p>
    </div>
  )
}

function Payer({ preview }: { preview: CasePreview }) {
  const { t } = useTranslation('common')
  return (
    <section
      aria-label={t('enforcement.file.payer')}
      className="grid gap-3 rounded-xl border border-primary bg-surface p-4"
    >
      {preview.payer ? (
        <Person
          title={`${t('enforcement.file.payer')} · ${t(`enforcement.payerRole.${preview.payer_role}`)}`}
          person={preview.payer}
        />
      ) : (
        <p className="m-0 text-sm text-bad">{t('enforcement.file.noPayer')}</p>
      )}
      {preview.informed_owner ? (
        <Person title={t('enforcement.file.informed')} person={preview.informed_owner} />
      ) : null}
    </section>
  )
}

function Filed({ cases }: { cases: EnforcementCase[] }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  return (
    <section className="grid gap-3 rounded-xl border border-line bg-surface p-4" role="status">
      <h3 className="m-0 text-base font-semibold">{t('enforcement.file.done')}</h3>
      <ul className="m-0 grid list-none gap-2 p-0">
        {cases.map((c) => (
          <li key={c.id} className="flex flex-wrap items-center gap-3">
            <span className="font-mono font-semibold">{c.case_no}</span>
            <span className="text-sm">
              {lang === 'bn' ? c.offence.title_bn : c.offence.title_en}
            </span>
            <span className="text-sm">{formatMoney(c.fine_amount, lang)}</span>
            <Can perm={['case.manage', 'case.view']}>
              <Link to={`/enforcement/${c.id}`} className="min-h-11 content-center underline">
                {t('enforcement.file.openCase')}
              </Link>
            </Can>
          </li>
        ))}
      </ul>
    </section>
  )
}

function CaseForm({ subjectType, subjectId }: { subjectType: SubjectType; subjectId: string }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const options = useCaseOptions()
  const file = useFileCases()
  const [codes, setCodes] = useState<string[]>([])
  const [driver, setDriver] = useState('')
  const [place, setPlace] = useState('')
  const [when, setWhen] = useState(localNow)
  const [ward, setWard] = useState('')
  const [division, setDivision] = useState('')
  const [notes, setNotes] = useState('')
  const [photos, setPhotos] = useState<{ id: string; name: string }[]>([])
  const [uploadKey, setUploadKey] = useState(0)
  // one key for the life of the form: after a lost answer a second tap files nothing twice (the
  // server frees the key itself when a filing fails)
  const [key] = useState(newRequestId)
  // the server's warning that this incident seems to have a case already
  const [duplicate, setDuplicate] = useState('')
  const preview = useCasePreview({
    subject_type: subjectType,
    subject_id: subjectId,
    driver_profile_id: driver || null,
    offence_codes: codes,
  })

  if (options.isLoading || preview.isLoading) return <LoadingState />
  if (options.isError || !options.data)
    return <ErrorState message={apiError(options.error)} onRetry={() => void options.refetch()} />
  if (preview.isError || !preview.data)
    return <ErrorState message={apiError(preview.error)} onRetry={() => void preview.refetch()} />
  if (file.data) return <Filed cases={file.data.cases} />

  const { offences, divisions, wards } = options.data
  const p = preview.data
  const chosenDivision = division || (divisions.length === 1 ? divisions[0]!.id : '')
  const ready = codes.length > 0 && place.trim() !== '' && ward !== '' && chosenDivision !== ''
  const toggle = (code: string) =>
    setCodes((now) => (now.includes(code) ? now.filter((c) => c !== code) : [...now, code]))
  const pickWard = (id: string) => {
    setWard(id)
    const mapped = wards.find((w) => w.id === id)?.division_id
    if (mapped && divisions.some((d) => d.id === mapped)) setDivision(mapped)
  }
  const send = (confirmed: boolean) => {
    setDuplicate('')
    file.mutate(
      {
        key,
        body: {
          subject_type: subjectType,
          subject_id: subjectId,
          driver_profile_id: driver || null,
          offence_codes: codes,
          police_division_id: chosenDivision,
          occurred_at: when ? new Date(when).toISOString() : null,
          place,
          ward_id: ward || null,
          notes,
          evidence_file_ids: photos.map((f) => f.id),
          ...(confirmed ? { confirm_duplicate: true } : {}),
        },
      },
      {
        onError: (error) => {
          if (isApiError(error) && error.code === 'CASE_POSSIBLE_DUPLICATE')
            setDuplicate(apiError(error))
          else toast.error(apiError(error))
        },
      },
    )
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    send(false)
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <p className="m-0">
        <span className="text-xs text-muted">{t(`enforcement.subjects.${subjectType}`)}: </span>
        <strong>{p.subject.label[lang]}</strong>
      </p>

      {subjectType === 'VEHICLE' ? (
        <Field
          label={t('enforcement.file.driver')}
          hint={
            p.driver_pays_when_identified
              ? t('enforcement.file.driverPays')
              : t('enforcement.file.ownerPays')
          }
        >
          {(id, describedBy) => (
            <select
              id={id}
              aria-describedby={describedBy}
              className={selectClass}
              value={driver}
              onChange={(e) => setDriver(e.target.value)}
            >
              <option value="">{t('enforcement.file.noDriver')}</option>
              {p.drivers.map((d) => (
                <option key={d.driver_profile_id} value={d.driver_profile_id}>
                  {(lang === 'bn' ? d.name_bn : d.name_en || d.name_bn) + ' · ' + d.driver_no}
                </option>
              ))}
            </select>
          )}
        </Field>
      ) : null}

      <fieldset className="m-0 grid gap-2 border-0 p-0">
        <legend className="mb-1 text-sm font-semibold">{t('enforcement.file.offences')}</legend>
        {offences.map((o) => {
          const fine = p.fines.find((f) => f.offence_code === o.offence_code)
          return (
            <label
              key={o.offence_code}
              className="flex min-h-11 items-center gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <input
                type="checkbox"
                className="h-5 w-5"
                checked={codes.includes(o.offence_code)}
                onChange={() => toggle(o.offence_code)}
              />
              <span className="flex-1">
                {lang === 'bn' ? o.title_bn : o.title_en}
                {fine?.is_repeat ? (
                  <span className="block text-xs text-bad">{t('enforcement.file.repeat')}</span>
                ) : null}
              </span>
              <strong>{formatMoney(fine ? fine.amount : o.fine_amount, lang)}</strong>
            </label>
          )
        })}
      </fieldset>

      <Payer preview={p} />

      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={t('enforcement.place')}
          value={place}
          maxLength={200}
          required
          onChange={(e) => setPlace(e.target.value)}
        />
        <TextField
          label={t('enforcement.occurred')}
          type="datetime-local"
          value={when}
          max={localNow()}
          onChange={(e) => setWhen(e.target.value)}
        />
        <Field label={t('enforcement.ward')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={ward}
              required
              onChange={(e) => pickWard(e.target.value)}
            >
              <option value="">{t('enforcement.file.choose')}</option>
              {wards.map((w) => (
                <option key={w.id} value={w.id}>
                  {formatNumber(w.number, lang)} · {lang === 'bn' ? w.name_bn : w.name_en}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('enforcement.file.division')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={chosenDivision}
              required
              onChange={(e) => setDivision(e.target.value)}
            >
              <option value="">{t('enforcement.file.choose')}</option>
              {divisions.map((d) => (
                <option key={d.id} value={d.id}>
                  {lang === 'bn' ? d.name_bn : d.name_en}
                </option>
              ))}
            </select>
          )}
        </Field>
      </div>
      <Field label={t('enforcement.notes')}>
        {(id) => (
          <textarea
            id={id}
            className={`${selectClass} min-h-24 py-2`}
            maxLength={500}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        )}
      </Field>

      <section className="grid gap-2" aria-labelledby="case-photos">
        <h3 id="case-photos" className="m-0 text-sm font-semibold">
          {t('enforcement.file.photos')}
        </h3>
        {photos.length > 0 ? (
          <ul className="m-0 grid list-none gap-2 p-0">
            {photos.map((f) => (
              <li key={f.id} className="flex items-center justify-between gap-2 text-sm">
                <span>{f.name}</span>
                <Button
                  type="button"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setPhotos((now) => now.filter((x) => x.id !== f.id))}
                >
                  {t('enforcement.file.removePhoto')}
                </Button>
              </li>
            ))}
          </ul>
        ) : null}
        <FileUpload
          key={uploadKey}
          purpose="EVIDENCE"
          onUploaded={(uploaded) => {
            setPhotos((now) => [...now, { id: uploaded.id, name: uploaded.original_name }])
            setUploadKey((k) => k + 1)
          }}
        />
      </section>

      <p className="m-0 text-lg" aria-live="polite">
        {t('enforcement.file.total')}: <strong>{formatMoney(p.total, lang)}</strong>
      </p>
      <Button
        type="submit"
        className="min-h-12"
        disabled={!ready || file.isPending || preview.isFetching}
      >
        {t('enforcement.file.submit')}
      </Button>
      <ConfirmDialog
        open={duplicate !== ''}
        title={t('enforcement.file.duplicateTitle')}
        description={duplicate}
        confirmLabel={t('enforcement.file.duplicateConfirm')}
        onConfirm={() => send(true)}
        onCancel={() => setDuplicate('')}
      />
    </form>
  )
}

/** File a case (X4.1): from a QR scan or a profile (`?subject=&id=`), or by searching here. The
 * payer and the amounts are shown before anything is saved. */
export default function FileCasePage() {
  const { t } = useTranslation('common')
  const [params, setParams] = useSearchParams()
  const subject = params.get('subject') as SubjectType | null
  const id = params.get('id') ?? ''
  const chosen = subject && SUBJECTS.includes(subject) && id ? subject : null
  return (
    <div className="grid max-w-3xl gap-4">
      <PageHeader
        title={t('enforcement.file.title')}
        actions={
          chosen ? (
            <Button variant="outline" className="min-h-11" onClick={() => setParams({})}>
              {t('enforcement.file.change')}
            </Button>
          ) : undefined
        }
      />
      {chosen ? (
        <CaseForm key={`${chosen}-${id}`} subjectType={chosen} subjectId={id} />
      ) : (
        <Search />
      )}
    </div>
  )
}
