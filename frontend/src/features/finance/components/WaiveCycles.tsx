import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useWaiveCycle } from '../api/financeApi'
import type { CycleBox } from '../types'

/** Waive an open or overdue renewal year, with a reason (`cycle.waive`; the server checks). */
export function WaiveCycles({ cycles }: { cycles: CycleBox[] }) {
  const access = useAccess()
  const waivable = cycles.filter((c) => c.status === 'OPEN' || c.status === 'OVERDUE')
  if (!access.has('cycle.waive') || waivable.length === 0) return null
  return <WaiveForm cycles={waivable} />
}

function WaiveForm({ cycles }: { cycles: CycleBox[] }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const waive = useWaiveCycle()
  const [id, setId] = useState('')
  const [reason, setReason] = useState('')
  const picked = cycles.find((c) => c.id === id) ?? cycles[0]
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      aria-label={t('cycle.waive')}
      onSubmit={(e) => {
        e.preventDefault()
        if (!picked || !reason.trim()) return
        waive.mutate({ id: picked.id, reason: reason.trim() }, { onSuccess: () => setReason('') })
      }}
    >
      <label className="grid gap-1 text-sm">
        {t('cycle.waiveYear')}
        <select
          className="min-h-11 rounded-md border border-line bg-surface px-2"
          value={picked?.id ?? ''}
          onChange={(e) => setId(e.target.value)}
        >
          {cycles.map((c) => (
            <option key={c.id} value={c.id}>
              {formatNumber(c.cycle_no, lang)} · {t(`cycle.status.${c.status}`)}
            </option>
          ))}
        </select>
      </label>
      <label className="grid gap-1 text-sm">
        {t('cycle.waiveReason')}
        <Input value={reason} onChange={(e) => setReason(e.target.value)} className="h-11" />
      </label>
      <Button type="submit" className="min-h-11" disabled={!reason.trim() || waive.isPending}>
        {t('cycle.waive')}
      </Button>
      {waive.isError ? (
        <p role="alert" className="m-0 basis-full text-sm text-bad">
          {apiError(waive.error)}
        </p>
      ) : null}
    </form>
  )
}
