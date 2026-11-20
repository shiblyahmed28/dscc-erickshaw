import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { PersonPicker } from '@/features/person/components/PersonPicker'
import type { PersonRow } from '@/features/person/types'
import { useApiError } from '@/shared/api/useApiError'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCreateVehicle } from '../api/vehicleApi'
import { VehicleForm } from '../components/VehicleForm'

/** Add an e-rickshaw: choose the owner first (an owner profile is created if needed), then the vehicle. */
export default function VehicleCreatePage() {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const create = useCreateVehicle()
  const [owner, setOwner] = useState<PersonRow | null>(null)
  const [error, setError] = useState<string | null>(null)
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)

  return (
    <div className="grid max-w-4xl gap-4">
      <PageHeader title={t('form.newTitle')} />
      <section
        aria-label={t('form.ownerSection')}
        className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      >
        <h3 className="m-0 text-sm font-semibold">{t('form.owner')}</h3>
        {owner ? (
          <p className="m-0 flex flex-wrap items-center gap-3">
            <span>
              {t('form.ownerPicked', {
                name: pickLang(owner as unknown as Record<string, unknown>, 'name', lang),
              })}{' '}
              <span dir="ltr" className="font-mono text-xs text-muted">
                {digits(owner.nid_masked)}
              </span>
            </span>
            <Button variant="outline" size="sm" onClick={() => setOwner(null)}>
              {t('form.ownerChange')}
            </Button>
          </p>
        ) : (
          <>
            <PersonPicker
              label={t('form.ownerSearch')}
              kind="persons"
              onPick={setOwner}
              emptyText={t('form.ownerNone')}
            />
            <Link to="/persons/new" className="text-sm">
              {t('form.ownerAdd')}
            </Link>
          </>
        )}
      </section>
      {owner ? (
        <VehicleForm
          mode="create"
          submitting={create.isPending}
          error={error}
          onCancel={() => void navigate(-1)}
          onSubmit={(body) => {
            setError(null)
            create
              .mutateAsync({
                ...body,
                owner_person: owner.id,
                chassis_no: body.chassis_no ?? '',
                motor_no: body.motor_no ?? '',
              })
              .then((v) => {
                toast.success(t('form.created'))
                void navigate(`/vehicles/${v.id}`)
              })
              .catch((e: unknown) => setError(apiError(e)))
          }}
        />
      ) : null}
    </div>
  )
}
