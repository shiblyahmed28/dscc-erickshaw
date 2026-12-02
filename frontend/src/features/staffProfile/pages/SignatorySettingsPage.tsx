import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useUsers } from '@/features/iam/api/iamApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import { useSaveSignatory, useSignatory } from '../api/staffProfileApi'
import { StaffImage } from '../components/StaffImage'
import type { Signatory, SignatoryPerson } from '../types'

const KINDS = ['plate', 'card', 'mushak', 'licence'] as const

function Preview({ s, kind }: { s: Signatory; kind: (typeof KINDS)[number] }) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const p: SignatoryPerson | null = s[kind]
  const name = p ? (lang === 'bn' ? p.name_bn || p.name_en : p.name_en || p.name_bn) : ''
  const designation = p
    ? lang === 'bn'
      ? p.designation_bn || p.designation_en
      : p.designation_en || p.designation_bn
    : ''
  return (
    <figure
      className="m-0 grid gap-1 rounded-lg border border-line bg-white p-3 text-center text-black"
      aria-label={t(`signatory.preview.${kind}`)}
    >
      <StaffImage
        fileId={p?.signature_file ?? null}
        alt={name}
        empty={t('signatory.none')}
        className="mx-auto h-16 w-48"
      />
      <figcaption className="grid text-sm">
        <strong>{name || '—'}</strong>
        {designation ? <span>{designation}</span> : null}
        <span>{lang === 'bn' ? s.title_bn : s.title_en}</span>
        <span>{lang === 'bn' ? s.office_bn : s.office_en}</span>
      </figcaption>
    </figure>
  )
}

/** Settings → Signatory: whose signature and printed title go on plates, cards, Mushak-6.3 and
 * licences. */
export default function SignatorySettingsPage() {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const apiError = useApiError()
  const q = useSignatory()
  const users = useUsers({ search: '', is_active: 'true' }, 1)
  const save = useSaveSignatory()
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const s = q.data
  const value = (k: string, fallback: string) => draft[k] ?? fallback
  const staff = (users.data?.results ?? []).filter((u) => u.user_type === 'STAFF')
  const eligible = staff.filter((u) => u.has_signature)
  const without = staff.filter((u) => !u.has_signature)
  const label = (u: (typeof staff)[number]) =>
    (lang === 'bn' ? u.full_name_bn : u.full_name_en || u.full_name_bn) || u.email

  const submit = () => {
    setError(null)
    const body: Record<string, string | null> = {}
    for (const k of KINDS) if (k in draft) body[k] = draft[k] || null
    for (const k of ['title_bn', 'title_en', 'office_bn', 'office_en'] as const)
      if (k in draft) body[k] = draft[k] ?? ''
    save
      .mutateAsync(body)
      .then(() => {
        setDraft({})
        toast.success(t('staff.saved'))
      })
      .catch((e: unknown) => setError(apiError(e)))
  }

  return (
    <div className="grid gap-4">
      <PageHeader title={t('signatory.title')} subtitle={t('signatory.subtitle')} />
      {eligible.length === 0 && !users.isLoading ? (
        <p role="status" className="m-0 rounded-xl border border-line bg-surface p-3 text-sm">
          {t('signatory.needSignature')}
        </p>
      ) : null}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {KINDS.map((k) => (
          <section
            key={k}
            className="grid content-start gap-3 rounded-xl border border-line bg-surface p-4"
          >
            <Field label={t(`signatory.kind.${k}`)}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={value(k, s[k]?.user_id ?? '')}
                  onChange={(e) => setDraft((d) => ({ ...d, [k]: e.target.value }))}
                >
                  <option value="">{t('signatory.none')}</option>
                  {eligible.map((u) => (
                    <option key={u.id} value={u.id}>
                      {label(u)}
                    </option>
                  ))}
                  {without.map((u) => (
                    <option key={u.id} value={u.id} disabled>
                      {label(u)} — {t('signatory.noSignature')}
                    </option>
                  ))}
                  {s[k] && !eligible.some((u) => u.id === s[k]?.user_id) ? (
                    <option value={s[k]?.user_id}>{s[k]?.name_bn || s[k]?.name_en}</option>
                  ) : null}
                </select>
              )}
            </Field>
            <Preview s={s} kind={k} />
          </section>
        ))}
      </div>
      <fieldset className="grid gap-3 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">{t('signatory.printed')}</legend>
        <TextField
          label={t('signatory.titleBn')}
          value={value('title_bn', s.title_bn)}
          onChange={(e) => setDraft((d) => ({ ...d, title_bn: e.target.value }))}
        />
        <TextField
          label={t('signatory.titleEn')}
          value={value('title_en', s.title_en)}
          onChange={(e) => setDraft((d) => ({ ...d, title_en: e.target.value }))}
        />
        <TextField
          label={t('signatory.officeBn')}
          value={value('office_bn', s.office_bn)}
          onChange={(e) => setDraft((d) => ({ ...d, office_bn: e.target.value }))}
        />
        <TextField
          label={t('signatory.officeEn')}
          value={value('office_en', s.office_en)}
          onChange={(e) => setDraft((d) => ({ ...d, office_en: e.target.value }))}
        />
      </fieldset>
      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <Button
        className="min-h-12 justify-self-start"
        onClick={submit}
        disabled={save.isPending || Object.keys(draft).length === 0}
      >
        {t('form.save')}
      </Button>
    </div>
  )
}
