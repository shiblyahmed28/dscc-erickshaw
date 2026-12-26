import { useState } from 'react'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { type Check, useTagActions } from '../api/tagsApi'
import { OutcomeChip } from './chips'
import { useReason } from './useReason'

/** Check the address a chip showed on a tap. For an administrator's test or a roadside question:
 * the inspection screens (X13.2) and the officer app call the same endpoint. */
export function CheckTab() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const reason = useReason()
  const { verify } = useTagActions()
  const [url, setUrl] = useState('')
  const [chassis, setChassis] = useState('')
  const [plate, setPlate] = useState('')
  const [place, setPlace] = useState('')
  const [result, setResult] = useState<Check | null>(null)
  const yes = (v: boolean) => (v ? t('check.yes') : t('check.no'))
  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">{t('check.help')}</p>
      <form
        aria-label={t('tabs.check')}
        className="grid gap-3 rounded-xl border border-line bg-surface p-4"
        onSubmit={(e) => {
          e.preventDefault()
          verify.mutate(
            {
              url: url.trim(),
              ...(chassis.trim() ? { chassis_id: chassis.trim() } : {}),
              ...(plate.trim() ? { plate_id: plate.trim() } : {}),
              place: place.trim(),
            },
            { onSuccess: setResult, onError: (error: unknown) => toast.error(apiError(error)) },
          )
        }}
      >
        <Field label={t('check.url')}>
          {(id) => (
            <textarea
              id={id}
              rows={2}
              autoComplete="off"
              spellCheck={false}
              className="rounded-md border border-line bg-surface p-2 font-mono text-[13px]"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
            />
          )}
        </Field>
        <div className="grid gap-3 sm:grid-cols-3">
          <TextField
            label={t('check.chassis')}
            value={chassis}
            onChange={(e) => setChassis(e.target.value)}
          />
          <TextField
            label={t('check.plate')}
            value={plate}
            onChange={(e) => setPlate(e.target.value)}
          />
          <TextField
            label={t('check.place')}
            value={place}
            onChange={(e) => setPlace(e.target.value)}
          />
        </div>
        <Button
          type="submit"
          className="min-h-11 justify-self-start"
          disabled={!url.trim() || verify.isPending}
        >
          {t('check.run')}
        </Button>
      </form>
      {result ? (
        <section
          aria-label={t('check.result')}
          className="grid gap-2 rounded-xl border border-line bg-surface p-4"
        >
          <h2 className="m-0 flex items-center gap-2 text-base font-semibold">
            {t('check.result')} <OutcomeChip outcome={result.outcome} />
          </h2>
          <dl className="m-0 grid gap-1 text-sm sm:grid-cols-[14rem_1fr]">
            {result.reason ? (
              <>
                <dt className="text-muted">{t('check.reason')}</dt>
                <dd className="m-0">{reason(result.reason)}</dd>
              </>
            ) : null}
            <dt className="text-muted">{t('check.uid')}</dt>
            <dd className="m-0 font-mono">{result.uid || '—'}</dd>
            <dt className="text-muted">{t('check.authentic')}</dt>
            <dd className="m-0">{yes(result.authentic)}</dd>
            <dt className="text-muted">{t('check.counter')}</dt>
            <dd className="m-0">
              {result.counter == null ? '—' : formatNumber(result.counter, lang)}
            </dd>
            <dt className="text-muted">{t('check.tamper')}</dt>
            <dd className="m-0">{t(`tamper.${result.tamper}`)}</dd>
            <dt className="text-muted">{t('check.match')}</dt>
            <dd className="m-0">{t(`match.${result.match}`)}</dd>
            {result.flags.length ? (
              <>
                <dt className="text-muted">{t('check.flags')}</dt>
                <dd className="m-0">
                  {result.flags.map((f) => t(`flag.${f}`, { defaultValue: f })).join(', ')}
                </dd>
              </>
            ) : null}
          </dl>
          {result.blocked ? (
            <p role="alert" className="m-0 font-semibold text-bad">
              {t('check.blocked')}
            </p>
          ) : null}
        </section>
      ) : null}
    </div>
  )
}
