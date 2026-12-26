import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, TextField } from '@/features/iam/components/fields'
import { TagStatusChip } from '@/features/tags/components/chips'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { uploadFile } from '@/shared/files/upload'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  portalSheet,
  usePortalAllocation,
  usePortalAllocations,
  usePortalChipActions,
  usePortalReplacements,
} from '../api/chipsApi'

const VARIANT: Record<string, ChipVariant> = {
  HANDED_OVER: 'warning',
  RECEIVED: 'good',
  CLOSED: 'neutral',
}

function InstallForm({ numbersByDscc }: { numbersByDscc: boolean }) {
  const { t } = useTranslation('tags')
  const apiError = useApiError()
  const { install } = usePortalChipActions()
  const [url, setUrl] = useState('')
  const [chassisNo, setChassisNo] = useState('')
  const [photo, setPhoto] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const ready = url.trim() !== '' && photo !== null && (numbersByDscc || chassisNo.trim() !== '')
  return (
    <form
      aria-label={t('portal.install.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (!photo) return
        setBusy(true)
        // the picture first (it is the plate with the chip), then the first tap with it
        uploadFile({ file: photo, purpose: 'VEHICLE_PHOTO' })
          .then((file) =>
            install.mutateAsync({ url: url.trim(), chassisNo: chassisNo.trim(), photo: file.id }),
          )
          .then(() => {
            toast.success(t('portal.install.done'))
            setUrl('')
            setChassisNo('')
            setPhoto(null)
          })
          .catch((error: unknown) => toast.error(apiError(error)))
          .finally(() => setBusy(false))
      }}
    >
      <h3 className="m-0 text-base font-semibold">{t('portal.install.title')}</h3>
      <p className="m-0 text-sm text-muted">{t('portal.install.help')}</p>
      <Field label={t('tap.url')}>
        {(id) => (
          <textarea
            id={id}
            rows={2}
            dir="ltr"
            autoComplete="off"
            spellCheck={false}
            className="rounded-md border border-line bg-surface p-2 font-mono text-[13px]"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        )}
      </Field>
      <TextField
        label={numbersByDscc ? t('portal.install.chassisOptional') : t('portal.install.chassis')}
        value={chassisNo}
        onChange={(e) => setChassisNo(e.target.value)}
      />
      <Field label={t('portal.install.photo')}>
        {(id) => (
          <input
            id={id}
            type="file"
            accept="image/*"
            capture="environment"
            className="text-sm"
            onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
          />
        )}
      </Field>
      <div>
        <Button type="submit" className="min-h-11" disabled={!ready || busy}>
          {t('portal.install.run')}
        </Button>
      </div>
    </form>
  )
}

function Lines({ id }: { id: string }) {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const q = usePortalAllocation(id)
  const { requestReplacement } = usePortalChipActions()
  const [line, setLine] = useState<string | null>(null)
  const [reason, setReason] = useState('')
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const a = q.data
  if (!a) return <LoadingState />
  return (
    <div className="grid gap-3">
      {a.status === 'RECEIVED' ? <InstallForm numbersByDscc={a.numbers_by_dscc} /> : null}
      {line ? (
        <form
          aria-label={t('portal.replace.title')}
          className="grid gap-3 rounded-xl border border-line bg-surface p-4"
          onSubmit={(e) => {
            e.preventDefault()
            requestReplacement.mutate(
              { line, reason: reason.trim() },
              {
                onSuccess: () => {
                  toast.success(t('portal.replace.sent'))
                  setLine(null)
                  setReason('')
                },
                onError: (error: unknown) => toast.error(apiError(error)),
              },
            )
          }}
        >
          <TextField
            label={t('portal.replace.reason')}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <div className="flex gap-2">
            <Button type="submit" className="min-h-11" disabled={!reason.trim()}>
              {t('portal.replace.send')}
            </Button>
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() => setLine(null)}
            >
              {t('allocations.close')}
            </Button>
          </div>
        </form>
      ) : null}
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm" aria-label={t('allocations.lines')}>
          <thead>
            <tr className="text-left text-muted">
              <th className="p-2">{t('allocations.line.uid')}</th>
              <th className="p-2">{t('allocations.line.chassis')}</th>
              <th className="p-2">{t('allocations.line.status')}</th>
              <th className="p-2">{t('allocations.line.installed')}</th>
              <th className="p-2" />
            </tr>
          </thead>
          <tbody>
            {a.lines.map((l) => (
              <tr key={l.id} className="border-t border-line">
                <td className="p-2 font-mono text-[12.5px]">{l.uid}</td>
                <td className="p-2 font-mono text-[12.5px]">{l.chassis_no || '—'}</td>
                <td className="p-2">
                  <TagStatusChip status={l.tag_status} />
                </td>
                <td className="p-2">{l.installed_at ? formatDate(l.installed_at, lang) : '—'}</td>
                <td className="p-2">
                  {/* also before it is installed: a chip can be lost or blocked in the store (B-114) */}
                  {a.status === 'RECEIVED' && !l.replacement_open ? (
                    <Button size="sm" variant="outline" onClick={() => setLine(l.id)}>
                      {t('portal.replace.ask')}
                    </Button>
                  ) : l.replacement_open ? (
                    <StatusChip variant="warning">{t('replacements.status.REQUESTED')}</StatusChip>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

/** The manufacturer's chassis chips (X13.2): sign for what DSCC handed over, install a chip on a
 * chassis with its first tap, and ask for a replacement of a damaged or lost one. */
export default function ManufacturerChipsPage() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const q = usePortalAllocations()
  const replacements = usePortalReplacements()
  const { receive } = usePortalChipActions()
  const [selected, setSelected] = useState<string | null>(null)
  const rows = q.data?.results ?? []
  return (
    <div className="grid gap-4">
      <PageHeader title={t('portal.title')} subtitle={t('portal.subtitle')} />
      {q.isError ? (
        <ErrorState onRetry={() => void q.refetch()} />
      ) : q.isPending ? (
        <LoadingState />
      ) : rows.length === 0 ? (
        <EmptyState title={t('portal.none')} description={t('portal.noneHelp')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('tabs.allocations')}>
          {rows.map((a) => (
            <li
              key={a.id}
              className="grid gap-2 rounded-xl border border-line bg-surface p-3"
              data-testid={`allocation-${a.allocation_no}`}
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono font-semibold">{a.allocation_no}</span>
                <StatusChip variant={VARIANT[a.status] ?? 'neutral'}>
                  {t(`allocations.status.${a.status}`)}
                </StatusChip>
                <span className="text-sm">
                  {a.model_name} · {formatNumber(a.installed_count, lang)}/
                  {formatNumber(a.quantity, lang)}
                </span>
                <span className="text-xs text-muted">{formatDate(a.created_at, lang)}</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {a.status === 'HANDED_OVER' ? (
                  <Button
                    className="min-h-11"
                    disabled={receive.isPending}
                    onClick={() =>
                      receive.mutate(a.id, {
                        onSuccess: () => toast.success(t('portal.received')),
                        onError: (e: unknown) => toast.error(apiError(e)),
                      })
                    }
                  >
                    {t('portal.receive')}
                  </Button>
                ) : null}
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setSelected(selected === a.id ? null : a.id)}
                >
                  {selected === a.id ? t('allocations.close') : t('portal.open')}
                </Button>
                {a.has_pdf ? (
                  <Button
                    variant="outline"
                    className="min-h-11"
                    onClick={() =>
                      void portalSheet(a.id).catch((e: unknown) => toast.error(apiError(e)))
                    }
                  >
                    {t('allocations.sheet')}
                  </Button>
                ) : null}
              </div>
              {selected === a.id ? <Lines id={a.id} /> : null}
            </li>
          ))}
        </ul>
      )}
      {(replacements.data ?? []).length > 0 ? (
        <section className="grid gap-2">
          <h2 className="m-0 text-base font-semibold">{t('replacements.title')}</h2>
          <ul className="m-0 grid list-none gap-2 p-0">
            {(replacements.data ?? []).map((r) => (
              <li key={r.id} className="rounded-lg border border-line bg-surface p-2 text-sm">
                <span className="font-mono">{r.chassis_no || r.old_uid}</span> ·{' '}
                {t(`replacements.status.${r.status}`)} · {r.reason}
                {r.decision_note ? ` · ${r.decision_note}` : ''}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  )
}
