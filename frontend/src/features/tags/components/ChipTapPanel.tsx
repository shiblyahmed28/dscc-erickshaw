import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import type { ChipCheck } from '../api/tagsApi'
import { OutcomeChip } from './chips'
import { useReason } from './useReason'

/** What a check of a chassis chip found, for an officer: the outcome, why it failed, and what to do
 * when the tap proved nothing. A citizen never sees this component (X13 §0.4). */
export function ChipResult({ check }: { check: ChipCheck }) {
  const { t } = useTranslation('tags')
  const reason = useReason()
  return (
    <div
      role="status"
      data-testid="chip-result"
      className="grid gap-1 rounded-lg border border-line bg-surface p-3 text-sm"
    >
      <div className="flex flex-wrap items-center gap-2">
        <OutcomeChip outcome={check.outcome} />
        {check.reason ? <span>{reason(check.reason)}</span> : null}
      </div>
      {check.retry ? <p className="m-0 text-muted">{t('tap.retry')}</p> : null}
      {check.recorded ? (
        <p className="m-0 text-muted">{check.ok ? t('tap.recordedPass') : t('tap.recordedFail')}</p>
      ) : null}
      {check.flags.length > 0 ? (
        <p className="m-0 text-warn">{check.flags.map((f) => t(`flag.${f}`, f)).join(' · ')}</p>
      ) : null}
    </div>
  )
}

/** Paste or scan the address a chip showed on its tap (a USB NFC reader types it; the officer app
 * reads it from the phone) and send it to the server, which judges it. The address goes in the
 * request body, never in the address bar. */
export function ChipTapPanel({
  run,
  disabled,
  onChecked,
}: {
  run: (url: string) => Promise<ChipCheck>
  disabled?: boolean
  onChecked?: (check: ChipCheck) => void
}) {
  const { t } = useTranslation('tags')
  const apiError = useApiError()
  const [url, setUrl] = useState('')
  const [pending, setPending] = useState(false)
  const [result, setResult] = useState<ChipCheck | null>(null)
  const submit = () => {
    setPending(true)
    run(url.trim())
      .then((check) => {
        setResult(check)
        if (!check.retry) setUrl('')
        onChecked?.(check)
      })
      .catch((e: unknown) => toast.error(apiError(e)))
      .finally(() => setPending(false))
  }
  return (
    <div className="grid gap-3">
      <p className="m-0 text-sm text-muted">{t('tap.help')}</p>
      <Field label={t('tap.url')}>
        {(id) => (
          <textarea
            id={id}
            rows={2}
            dir="ltr"
            autoComplete="off"
            spellCheck={false}
            disabled={disabled || pending}
            className="rounded-md border border-line bg-surface p-2 font-mono text-[13px]"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        )}
      </Field>
      <div>
        <Button
          type="button"
          className="min-h-11"
          disabled={disabled || pending || url.trim() === ''}
          onClick={submit}
        >
          {t('tap.run')}
        </Button>
      </div>
      {result ? <ChipResult check={result} /> : null}
    </div>
  )
}
