import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAddModel, usePortalMe, usePortalModels } from '../api/portalApi'
import { LicenceBanner } from '../components/LicenceBanner'

/** The manufacturer's models: each has 2 or 4 seats (only the seats DSCC allowed). */
export default function ManufacturerModelsPage() {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const apiError = useApiError()
  const me = usePortalMe()
  const models = usePortalModels()
  const add = useAddModel()
  const [name, setName] = useState('')
  const [seats, setSeats] = useState('')
  const digits = (v: number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const allowed = me.data?.seats ?? []
  const chosen = seats || String(allowed[0] ?? '')

  const save = () =>
    add
      .mutateAsync({ model_name: name.trim(), seats: Number(chosen) })
      .then(() => {
        toast.success(t('models.saved'))
        setName('')
      })
      .catch((e: unknown) => toast.error(apiError(e)))

  if (models.isPending) return <LoadingState />
  if (models.isError) return <ErrorState onRetry={() => void models.refetch()} />
  return (
    <div className="grid gap-4">
      <PageHeader title={t('models.title')} subtitle={t('models.subtitle')} />
      <LicenceBanner />
      <Can perm="manufacturer.chassis_manage">
        <form
          className="grid gap-3 rounded-2xl border border-line bg-surface p-4 sm:grid-cols-[1fr_10rem_auto]"
          onSubmit={(e) => {
            e.preventDefault()
            void save()
          }}
        >
          <TextField
            label={t('models.name')}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Field label={t('models.seats')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={chosen}
                onChange={(e) => setSeats(e.target.value)}
              >
                {allowed.map((s) => (
                  <option key={s} value={s}>
                    {digits(s)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Button
            type="submit"
            className="min-h-11 self-end"
            disabled={!name.trim() || !chosen || add.isPending}
          >
            {t('models.add')}
          </Button>
        </form>
      </Can>
      {models.data.length === 0 ? (
        <EmptyState title={t('models.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {models.data.map((m) => (
            <li
              key={m.id}
              className="flex items-center justify-between rounded-2xl border border-line bg-surface p-3"
              data-testid="model"
            >
              <strong>{m.model_name}</strong>
              <span className="flex items-center gap-2">
                {t('models.seatsOf', { seats: digits(m.seats) })}
                <StatusChip
                  variant={
                    m.status === 'APPROVED'
                      ? 'good'
                      : m.status === 'PENDING'
                        ? 'warning'
                        : 'critical'
                  }
                >
                  {t(`models.modelStatus.${m.status}`)}
                </StatusChip>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
