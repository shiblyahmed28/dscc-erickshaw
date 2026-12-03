import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import type { FileUrl } from '@/shared/files/useFileUrl'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type Speedometer, useSpeedometerActions, useSpeedometers } from '../api/manufacturingApi'

const EMPTY = {
  maker: '',
  model_name: '',
  buet_approval_no: '',
  buet_approved_on: '',
  valid_until: '',
  certificate: '',
}

function SpeedometerForm({ row, onDone }: { row?: Speedometer; onDone: () => void }) {
  const { t } = useTranslation('manufacturer')
  const apiError = useApiError()
  const { create, update } = useSpeedometerActions()
  const [values, setValues] = useState(() =>
    row
      ? {
          maker: row.maker,
          model_name: row.model_name,
          buet_approval_no: row.buet_approval_no,
          buet_approved_on: row.buet_approved_on,
          valid_until: row.valid_until,
          certificate: row.certificate,
        }
      : EMPTY,
  )
  const [fileName, setFileName] = useState(row?.certificate_name ?? '')
  const set = (key: keyof typeof EMPTY, value: string) => setValues((v) => ({ ...v, [key]: value }))
  const title = row ? t('speedometers.edit') : t('speedometers.add')
  const callbacks = {
    onSuccess: () => {
      toast.success(t('speedometers.saved'))
      onDone()
    },
    onError: (e: unknown) => toast.error(apiError(e)),
  }
  const input = (key: keyof typeof EMPTY, type = 'text') => (
    <TextField
      label={t(`speedometers.${key}`)}
      type={type}
      value={values[key]}
      onChange={(e) => set(key, e.target.value)}
    />
  )
  return (
    <form
      aria-label={title}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (row) update.mutate({ id: row.id, ...values }, callbacks)
        else create.mutate(values, callbacks)
      }}
    >
      <h2 className="m-0 text-base font-semibold">{title}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        {input('maker')}
        {input('model_name')}
        {input('buet_approval_no')}
        {input('buet_approved_on', 'date')}
        {input('valid_until', 'date')}
      </div>
      <div className="grid gap-1">
        <span className="text-sm">{t('speedometers.certificate')}</span>
        {fileName ? <span className="text-sm text-muted">{fileName}</span> : null}
        <FileUpload
          purpose="SPEEDOMETER_CERT"
          onUploaded={(file) => {
            set('certificate', file.id)
            setFileName(file.original_name)
          }}
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          className="min-h-11"
          disabled={Object.values(values).some((v) => !v) || create.isPending || update.isPending}
        >
          {t('speedometers.save')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onDone}>
          {t('speedometers.close')}
        </Button>
      </div>
    </form>
  )
}

/** The administrator's master of BUET-approved speedometers (X5.1). Nothing is deleted. */
export default function SpeedometersPage() {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const apiError = useApiError()
  const q = useSpeedometers()
  const { update } = useSpeedometerActions()
  const [editing, setEditing] = useState<Speedometer | 'new' | null>(null)
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Dhaka' })

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />

  const openFile = (id: string) =>
    apiFetch<FileUrl>(`/core/files/${id}/url/`)
      .then(({ url }) => window.open(url, '_blank', 'noopener'))
      .catch((e: unknown) => toast.error(apiError(e)))

  return (
    <div className="grid gap-4">
      <PageHeader title={t('speedometers.title')} subtitle={t('speedometers.help')} />
      <Can perm="speedometer.manage">
        {editing ? (
          <SpeedometerForm
            key={editing === 'new' ? 'new' : editing.id}
            {...(editing === 'new' ? {} : { row: editing })}
            onDone={() => setEditing(null)}
          />
        ) : (
          <Button className="min-h-11 justify-self-start" onClick={() => setEditing('new')}>
            {t('speedometers.add')}
          </Button>
        )}
      </Can>
      {q.data.length === 0 ? (
        <EmptyState title={t('speedometers.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {q.data.map((row) => (
            <li
              key={row.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <div>
                <p className="m-0 font-semibold">
                  {row.maker} · {row.model_name}
                </p>
                <p className="m-0 text-sm">
                  {row.buet_approval_no} · {formatDate(row.buet_approved_on, lang)} →{' '}
                  {formatDate(row.valid_until, lang)}
                </p>
                <StatusChip
                  variant={
                    !row.is_active ? 'neutral' : row.valid_until < today ? 'warning' : 'good'
                  }
                >
                  {!row.is_active
                    ? t('speedometers.off')
                    : row.valid_until < today
                      ? t('speedometers.expired')
                      : t('speedometers.active')}
                </StatusChip>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => void openFile(row.certificate)}
                >
                  {t('speedometers.openCertificate')}
                </Button>
                <Can perm="speedometer.manage">
                  <Button variant="outline" className="min-h-11" onClick={() => setEditing(row)}>
                    {t('speedometers.edit')}
                  </Button>
                  <Button
                    variant="outline"
                    className="min-h-11"
                    disabled={update.isPending}
                    onClick={() =>
                      update.mutate(
                        { id: row.id, is_active: !row.is_active },
                        {
                          onSuccess: () => toast.success(t('speedometers.saved')),
                          onError: (e) => toast.error(apiError(e)),
                        },
                      )
                    }
                  >
                    {row.is_active ? t('speedometers.switchOff') : t('speedometers.switchOn')}
                  </Button>
                </Can>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
