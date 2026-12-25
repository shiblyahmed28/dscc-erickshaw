import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

export type NidCheckOutcome = 'VERIFIED' | 'PARTIAL' | 'NOT_FOUND' | 'BLOCKED'

/** What the check returns right after it runs: the differing values are shown once, never stored. */
export interface NidCheckResult {
  result: NidCheckOutcome
  matched: string[]
  mismatched: { field: string; submitted?: string; on_record?: string }[]
  checked_at: string
}

/** A check read back from the server: only the names of the differing fields are kept. */
export interface LastNidCheck {
  result: NidCheckOutcome
  mismatched: { field: string }[]
  checked_at: string
  checked_by_name?: string
}

const VARIANT: Record<NidCheckOutcome, ChipVariant> = {
  VERIFIED: 'good',
  PARTIAL: 'warning',
  NOT_FOUND: 'critical',
  BLOCKED: 'critical',
}

interface Props {
  /** The endpoint to POST ("Verify NID") and the body to send, if any. */
  path: string
  body?: unknown
  /** The latest recorded check, shown until a new one is run. */
  last?: LastNidCheck | null
  /** Switches the button off, e.g. while no NID has been typed. */
  disabled?: boolean
}

/**
 * "Verify NID": compare the NID, names and date of birth with the NID service. The result is
 * advisory and never blocks anything. Shown to anyone who may see the person; the button needs
 * `person.nid_verify`.
 */
export function NidCheckPanel({ path, body, last, disabled }: Props) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const apiError = useApiError()
  const qc = useQueryClient()
  const [fresh, setFresh] = useState<NidCheckResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const run = useMutation({
    mutationFn: () => apiFetch<NidCheckResult>(path, { method: 'POST', body }),
    onSuccess: (r) => {
      setFresh(r)
      setError(null)
      for (const key of ['applications', 'approvals', 'profiles', 'person'])
        void qc.invalidateQueries({ queryKey: [key] })
    },
    onError: (e) => {
      setFresh(null)
      setError(apiError(e))
    },
  })
  const shown = fresh ?? last ?? null
  const rows: NidCheckResult['mismatched'] = fresh?.mismatched ?? last?.mismatched ?? []
  const shownValue = (field: string, value = '') =>
    field === 'date_of_birth' && value ? formatDate(value, lang) : value

  return (
    <section className="grid gap-2" aria-label={t('nidCheck.title')}>
      <div className="flex flex-wrap items-center gap-2">
        <Can perm="person.nid_verify">
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            disabled={disabled || run.isPending}
            onClick={() => run.mutate()}
          >
            {run.isPending ? t('nidCheck.checking') : t('nidCheck.button')}
          </Button>
        </Can>
        {shown ? (
          <StatusChip variant={VARIANT[shown.result]}>
            {t(`nidCheck.result.${shown.result}`)}
          </StatusChip>
        ) : null}
        {shown?.checked_at ? (
          <span className="text-xs text-muted">{formatDateTime(shown.checked_at, lang)}</span>
        ) : null}
      </div>
      {shown?.result === 'PARTIAL' && rows.length > 0 ? (
        <table className="w-full border-collapse text-sm" data-testid="nid-differences">
          <caption className="sr-only">{t('nidCheck.differences')}</caption>
          <thead>
            <tr className="text-start text-muted">
              <th className="px-2 py-1 text-start font-medium">{t('nidCheck.field')}</th>
              {fresh ? (
                <>
                  <th className="px-2 py-1 text-start font-medium">{t('nidCheck.submitted')}</th>
                  <th className="px-2 py-1 text-start font-medium">{t('nidCheck.onRecord')}</th>
                </>
              ) : null}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.field} className="border-t border-line">
                <td className="px-2 py-1">
                  {t(`nidCheck.fields.${r.field}`, { defaultValue: r.field })}
                </td>
                {fresh ? (
                  <>
                    <td className="px-2 py-1">{shownValue(r.field, r.submitted)}</td>
                    <td className="px-2 py-1">{shownValue(r.field, r.on_record)}</td>
                  </>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
      <p className="m-0 text-xs text-muted">{t('nidCheck.advisory')}</p>
    </section>
  )
}
