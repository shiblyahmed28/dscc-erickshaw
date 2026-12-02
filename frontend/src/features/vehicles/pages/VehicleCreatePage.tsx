import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { useCreatePerson } from '@/features/person/api/personApi'
import { PersonForm } from '@/features/person/components/PersonForm'
import { PersonPicker } from '@/features/person/components/PersonPicker'
import { SimilarPeople } from '@/features/person/components/SimilarPeople'
import type { PersonBody } from '@/features/person/types'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import type { PersonRow } from '@/features/person/types'
import { useApiError } from '@/shared/api/useApiError'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCreateVehicle } from '../api/vehicleApi'
import type { Chassis } from '@/features/chassis/types'
import { ChassisPick } from '../components/ChassisPick'
import { VehicleForm } from '../components/VehicleForm'

/** Add an e-rickshaw: choose the owner first (an owner profile is created if needed), then the vehicle. */
export default function VehicleCreatePage() {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const create = useCreateVehicle()
  const [owner, setOwner] = useState<PersonRow | null>(null)
  const [mode, setMode] = useState<'new' | 'migrated'>('new')
  const [chassis, setChassis] = useState<Chassis | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [addError, setAddError] = useState<string | null>(null)
  const [draft, setDraft] = useState<PersonBody | null>(null)
  const onDraft = useCallback((b: PersonBody) => setDraft(b), [])
  const createPerson = useCreatePerson()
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
                {digits(owner.nid) || '—'}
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
            <div className="flex flex-wrap items-center gap-3">
              <Can
                perm="person.create"
                fallback={
                  <Link to="/persons/new" className="text-sm">
                    {t('form.ownerAdd')}
                  </Link>
                }
              >
                <Button variant="outline" className="min-h-11" onClick={() => setAdding(true)}>
                  {t('form.ownerAddNew')}
                </Button>
              </Can>
            </div>
          </>
        )}
      </section>
      <Dialog open={adding} onOpenChange={setAdding}>
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-auto">
          <DialogHeader>
            <DialogTitle>{t('form.ownerAddNew')}</DialogTitle>
            <DialogDescription>{t('form.ownerAddNote')}</DialogDescription>
          </DialogHeader>
          {draft ? (
            <SimilarPeople
              query={{
                name_bn: draft.name_bn,
                date_of_birth: draft.date_of_birth || null,
                mobile: draft.mobile,
              }}
            />
          ) : null}
          <PersonForm
            mode="create"
            embedded
            submitLabel={t('form.ownerAddSave')}
            submitting={createPerson.isPending}
            error={addError}
            onDraftChange={onDraft}
            onCancel={() => setAdding(false)}
            onSubmit={(r) => {
              setAddError(null)
              createPerson
                .mutateAsync({ ...(r.body as PersonBody), as_owner: true, as_driver: false })
                .then((made) => {
                  setOwner(made)
                  setAdding(false)
                })
                .catch((e: unknown) => setAddError(apiError(e)))
            }}
          />
        </DialogContent>
      </Dialog>
      {owner ? (
        <div className="flex flex-wrap gap-2" role="group" aria-label={t('form.newTitle')}>
          <Button
            type="button"
            variant={mode === 'new' ? 'default' : 'outline'}
            onClick={() => setMode('new')}
          >
            {t('form.modeNew')}
          </Button>
          <Button
            type="button"
            variant={mode === 'migrated' ? 'default' : 'outline'}
            onClick={() => setMode('migrated')}
          >
            {t('form.modeMigrated')}
          </Button>
        </div>
      ) : null}
      {owner && mode === 'new' ? (
        <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
          <ChassisPick picked={chassis} onPick={setChassis} />
          {error ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {error}
            </p>
          ) : null}
          <div>
            <Button
              type="button"
              disabled={!chassis || create.isPending}
              onClick={() => {
                if (!chassis) return
                setError(null)
                create
                  .mutateAsync({
                    owner_person: owner.id,
                    acquired_by: 'NEW',
                    chassis_master: chassis.id,
                  })
                  .then((v) => {
                    toast.success(t('form.created'))
                    void navigate(`/vehicles/${v.id}`)
                  })
                  .catch((e: unknown) => setError(apiError(e)))
              }}
            >
              {t('form.chassisSave')}
            </Button>
          </div>
        </section>
      ) : null}
      {owner && mode === 'migrated' ? (
        <VehicleForm
          mode="create"
          submitting={create.isPending}
          error={error}
          onCancel={() => void navigate(-1)}
          onSubmit={(body) => {
            setError(null)
            create
              .mutateAsync({ ...body, owner_person: owner.id, acquired_by: 'MIGRATION' })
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
