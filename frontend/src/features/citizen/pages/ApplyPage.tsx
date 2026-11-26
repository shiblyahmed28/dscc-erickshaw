import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { TextField } from '@/features/iam/components/fields'
import { useCitizenMe, useStartApplication, type BasicBody } from '../api/citizenApi'

type Kind = 'NEW' | 'REGULARISE'

/** Step 1: NEW or REGULARISE in plain words, then the draft is created and the wizard opens. */
export default function ApplyPage() {
  const { t } = useTranslation('citizen')
  const apiError = useApiError()
  const navigate = useNavigate()
  const me = useCitizenMe()
  const start = useStartApplication()
  const [kind, setKind] = useState<Kind>('NEW')
  const [error, setError] = useState<string | null>(null)
  const [edits, setEdits] = useState<Partial<Record<keyof BasicBody, string>>>({})
  const profile = me.data?.profile
  const basic: Record<keyof BasicBody, string> = {
    name_bn: edits.name_bn ?? profile?.name_bn ?? '',
    name_en: edits.name_en ?? profile?.name_en ?? '',
    mobile: edits.mobile ?? profile?.mobile ?? '',
    email: edits.email ?? profile?.email ?? '',
  }
  if (me.isLoading) return <LoadingState />
  if (!me.data?.profile_complete)
    return (
      <div className="grid gap-3 rounded-xl border border-warn bg-warn/10 p-4">
        <p className="m-0">{t('apply.needProfile')}</p>
        <Button asChild className="min-h-11 justify-self-start">
          <Link to="/profile">{t('apply.completeProfile')}</Link>
        </Button>
      </div>
    )

  const go = () => {
    setError(null)
    start
      .mutateAsync({ type: kind, basic })
      .then((app) => void navigate(`/apply/${app.id}/pay`))
      .catch((e: unknown) => setError(apiError(e)))
  }
  return (
    <div className="grid gap-4">
      <PageHeader title={t('apply.title')} subtitle={t('apply.subtitle')} />
      <div role="radiogroup" aria-label={t('apply.title')} className="grid gap-3">
        {(['NEW', 'REGULARISE'] as const).map((k) => (
          <button
            key={k}
            type="button"
            role="radio"
            aria-checked={kind === k}
            onClick={() => setKind(k)}
            className={`grid min-h-20 content-start gap-1 rounded-xl border p-4 text-start ${kind === k ? 'border-brand bg-soft ring-2 ring-brand' : 'border-line bg-surface'}`}
          >
            <span className="font-semibold">{t(`apply.kind.${k}`)}</span>
            <span className="text-sm text-muted">{t(`apply.kindHelp.${k}`)}</span>
          </button>
        ))}
      </div>
      <fieldset className="grid gap-2 border-0 p-0">
        <legend className="mb-1 font-semibold">{t('apply.basic')}</legend>
        <TextField
          label={t('apply.nameBn')}
          lang="bn"
          value={basic.name_bn}
          onChange={(e) => setEdits((v) => ({ ...v, name_bn: e.target.value }))}
        />
        <TextField
          label={t('apply.nameEn')}
          value={basic.name_en}
          onChange={(e) => setEdits((v) => ({ ...v, name_en: e.target.value }))}
        />
        <TextField
          label={t('apply.mobile')}
          inputMode="tel"
          value={basic.mobile}
          onChange={(e) => setEdits((v) => ({ ...v, mobile: e.target.value }))}
        />
        <TextField
          label={t('apply.email')}
          type="email"
          value={basic.email}
          onChange={(e) => setEdits((v) => ({ ...v, email: e.target.value }))}
        />
      </fieldset>
      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <Button className="min-h-12 w-full" onClick={go} disabled={start.isPending}>
        {t('apply.buy')}
      </Button>
    </div>
  )
}
