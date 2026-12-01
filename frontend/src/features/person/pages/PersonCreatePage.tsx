import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { isApiError } from '@/shared/api/errors'
import { NidInput } from '@/shared/components/NidInput'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCreatePerson, useLookupNid } from '../api/personApi'
import { PersonForm, type FormResult } from '../components/PersonForm'
import { SimilarPeople } from '../components/SimilarPeople'
import { nidState } from '../lib/nid'
import type { PersonBody } from '../types'

interface Existing {
  id: string
  name: string
  nid: string
}

/**
 * Add a person: NID first. A known NID offers "Open existing record" (one person, one record);
 * an unknown one opens the Schedule I form. The server re-checks everything, including a lost race.
 */
export default function PersonCreatePage() {
  const { t } = useTranslation('person')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const lookup = useLookupNid()
  const create = useCreatePerson()
  const [nid, setNid] = useState('')
  const [phase, setPhase] = useState<'nid' | 'exists' | 'form'>('nid')
  const [existing, setExisting] = useState<Existing | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [draft, setDraft] = useState<PersonBody | null>(null)
  const onDraft = useCallback((b: PersonBody) => setDraft(b), [])
  const { state } = nidState(nid)
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)

  const edit = (value: string) => {
    setNid(value)
    setPhase('nid')
    setExisting(null)
    setError(null)
  }

  const check = async () => {
    setError(null)
    try {
      const found = await lookup.mutateAsync(nid)
      if (found) {
        setExisting({
          id: found.id,
          name: lang === 'bn' ? found.name_bn : found.name_en || found.name_bn,
          nid: found.nid,
        })
        setPhase('exists')
      } else {
        setPhase('form')
      }
    } catch (e) {
      setError(apiError(e))
    }
  }

  const save = async (r: FormResult) => {
    setError(null)
    try {
      const made = await create.mutateAsync({
        ...(r.body as PersonBody),
        ...(nid ? { nid } : {}), // a NID is optional: without one the person is added and flagged
        as_owner: r.asOwner,
        as_driver: r.asDriver,
      })
      toast.success(t('form.created'))
      void navigate(`/persons/${made.id}`)
    } catch (e) {
      if (isApiError(e) && e.code === 'PERSON_EXISTS' && typeof e.data?.person_id === 'string') {
        setExisting({
          id: e.data.person_id,
          name: String(e.data.name_bn ?? ''),
          nid, // the error never echoes a NID: it is the one just typed
        })
        setPhase('exists')
        return
      }
      setError(apiError(e))
    }
  }

  return (
    <div className="grid max-w-4xl gap-4">
      <PageHeader title={t('new.title')} subtitle={t('new.subtitle')} />
      <div className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <NidInput label={t('nid.label')} value={nid} onValueChange={edit} />
        <p className="m-0 text-[12.5px] text-muted">{t('new.nidNote')}</p>
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => void check()} disabled={state !== 'valid' || lookup.isPending}>
            {lookup.isPending ? t('new.checking') : t('new.check')}
          </Button>
          <Button
            variant="outline"
            onClick={() => {
              setNid('')
              setExisting(null)
              setError(null)
              setPhase('form')
            }}
          >
            {t('new.noNid')}
          </Button>
        </div>
        {phase === 'nid' && error ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {error}
          </p>
        ) : null}
      </div>

      {phase === 'exists' && existing ? (
        <div role="alert" className="grid gap-2 rounded-xl border border-warn bg-warn/10 p-4">
          <p className="m-0 font-semibold">{t('new.exists')}</p>
          <p className="m-0">
            {existing.name} · <span dir="ltr">{digits(existing.nid)}</span>
          </p>
          <div>
            <Button asChild>
              <Link to={`/persons/${existing.id}`}>{t('new.openExisting')}</Link>
            </Button>
          </div>
        </div>
      ) : null}

      {phase === 'form' ? (
        <>
          <p className="m-0 text-sm text-muted">{nid ? t('new.notFound') : t('new.noNidNote')}</p>
          {!nid && draft ? (
            <SimilarPeople
              query={{
                name_bn: draft.name_bn,
                date_of_birth: draft.date_of_birth || null,
                mobile: draft.mobile,
              }}
            />
          ) : null}
          <PersonForm
            onDraftChange={onDraft}
            mode="create"
            submitting={create.isPending}
            error={error}
            onSubmit={(r) => void save(r)}
            onCancel={() => void navigate(-1)}
          />
        </>
      ) : null}
    </div>
  )
}
