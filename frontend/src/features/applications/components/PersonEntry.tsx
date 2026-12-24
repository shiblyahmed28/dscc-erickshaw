import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useApiError } from '@/shared/api/useApiError'
import { NidInput } from '@/shared/components/NidInput'
import { Button } from '@/shared/components/ui/button'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useLookupNid } from '@/features/person/api/personApi'
import { PersonForm } from '@/features/person/components/PersonForm'
import { NidCheckPanel } from '@/features/person/nidCheck/NidCheckPanel'
import { SimilarPeople } from '@/features/person/components/SimilarPeople'
import type { PersonBody } from '@/features/person/types'
import { nidState } from '@/features/person/lib/nid'
import type { PersonDetail } from '@/features/person/types'
import type { FormData } from '../types'

/** What a person step stores: an existing person by id, or a new person's details (with the NID). */
export type PersonBlock = FormData

interface Props {
  /** The saved block (with a server `summary`) when a person has been chosen. */
  value: PersonBlock | undefined
  onChange: (block: PersonBlock | null) => void
  saving?: boolean
  /** The owner's present address (inside DSCC) decides the registration area. */
  requireAddress?: boolean
  /** The details taken when the form was sold: a new person starts with them. */
  prefill?: Partial<PersonBody>
}

/**
 * NID first: a known NID offers "use this person", an unknown one opens the person form. Nothing is
 * created here: the choice is saved in the draft and the person is created when it is submitted.
 */
export function PersonEntry({ value, onChange, saving, requireAddress, prefill }: Props) {
  const { t } = useTranslation('applications')
  const { t: tp } = useTranslation('person')
  const lang = useLang()
  const apiError = useApiError()
  const lookup = useLookupNid()
  const [nid, setNid] = useState('')
  const [found, setFound] = useState<PersonDetail | null>(null)
  const [isNew, setIsNew] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [draft, setDraft] = useState<PersonBody | null>(null)
  const onDraft = useCallback((b: PersonBody) => setDraft(b), [])
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const summary = value?.summary as
    { name_bn: string; name_en: string; nid: string; age: number | null } | undefined

  const reset = () => {
    setNid('')
    setFound(null)
    setIsNew(false)
    setMessage(null)
  }

  if (summary) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3">
        <span className="font-semibold">
          {lang === 'bn' ? summary.name_bn : summary.name_en || summary.name_bn}
        </span>
        <span dir="ltr" className="font-mono text-xs text-muted">
          {digits(summary.nid) || tp('nid.missing')}
        </span>
        {summary.age !== null ? (
          <span className="text-xs">{t('person.age', { n: digits(summary.age) })}</span>
        ) : null}
        <span className="text-xs text-muted">
          {value?.mode === 'new' ? t('person.newPerson') : t('person.existing')}
        </span>
        <Button
          variant="ghost"
          size="sm"
          className="ms-auto"
          onClick={() => {
            reset()
            onChange(null)
          }}
        >
          {t('person.change')}
        </Button>
      </div>
    )
  }

  const check = async () => {
    setMessage(null)
    try {
      const person = await lookup.mutateAsync(nid)
      setFound(person)
      setIsNew(person === null)
    } catch (e) {
      setMessage(apiError(e))
    }
  }

  return (
    <div className="grid gap-3">
      <div className="grid gap-2 rounded-xl border border-line bg-surface p-4">
        <NidInput
          label={tp('nid.label')}
          value={nid}
          onValueChange={(v) => {
            setNid(v)
            setFound(null)
            setIsNew(false)
          }}
        />
        <p className="m-0 text-[12.5px] text-muted">{t('person.nidKept')}</p>
        <div>
          <Button
            onClick={() => void check()}
            disabled={nidState(nid).state !== 'valid' || lookup.isPending}
          >
            {lookup.isPending ? t('person.checking') : t('person.check')}
          </Button>
          <Button
            variant="outline"
            className="ms-2"
            onClick={() => {
              setNid('')
              setFound(null)
              setMessage(null)
              setIsNew(true)
            }}
          >
            {t('person.noNid')}
          </Button>
        </div>
        {message ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {message}
          </p>
        ) : null}
      </div>

      {found ? (
        <div className="grid gap-2 rounded-xl border border-warn bg-warn/10 p-4">
          <p className="m-0 font-semibold">{t('person.found')}</p>
          <p className="m-0">
            {lang === 'bn' ? found.name_bn : found.name_en || found.name_bn} ·{' '}
            <span dir="ltr">{digits(found.nid) || tp('nid.missing')}</span>
          </p>
          <div>
            <Button
              disabled={saving}
              onClick={() => onChange({ mode: 'existing', person_id: found.id })}
            >
              {t('person.useThis')}
            </Button>
          </div>
        </div>
      ) : null}

      {isNew ? (
        <>
          <p className="m-0 text-sm text-muted">
            {nid ? t('person.addNew') : t('person.addNewNoNid')}
          </p>
          {!nid && draft ? (
            <SimilarPeople
              query={{
                name_bn: draft.name_bn,
                date_of_birth: draft.date_of_birth || null,
                mobile: draft.mobile,
              }}
            />
          ) : null}
          {nid ? (
            <NidCheckPanel
              path="/workflow/wizard/nid-check/"
              body={{
                nid,
                ...(draft?.name_bn ? { name_bn: draft.name_bn } : {}),
                ...(draft?.name_en ? { name_en: draft.name_en } : {}),
                ...(draft?.father_name ? { father_name: draft.father_name } : {}),
                ...(draft?.mother_name ? { mother_name: draft.mother_name } : {}),
                ...(draft?.date_of_birth ? { date_of_birth: draft.date_of_birth } : {}),
              }}
            />
          ) : null}
          <PersonForm
            onDraftChange={onDraft}
            mode="create"
            embedded
            prefill={prefill}
            requireAddress={Boolean(requireAddress)}
            submitLabel={t('person.useDetails')}
            submitting={Boolean(saving)}
            error={null}
            onSubmit={(r) =>
              onChange({ mode: 'new', person: { ...r.body, ...(nid ? { nid } : {}) } })
            }
            onCancel={reset}
          />
        </>
      ) : null}
    </div>
  )
}
