import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { formatDate, pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useManufacturers, useMasterActions, useModels } from '@/features/vehicles/api/vehicleApi'
import type { ApprovedModel, Manufacturer } from '@/features/vehicles/types'

const makerCol = createColumns<Manufacturer>()
const modelCol = createColumns<ApprovedModel>()

function Sample({ show }: { show: boolean }) {
  const { t } = useTranslation('fleet')
  return show ? <StatusChip variant="warning">{t('garages.sample')}</StatusChip> : null
}

function MakerDialog({
  open,
  onClose,
  maker,
}: {
  open: boolean
  onClose: () => void
  maker?: Manufacturer | null
}) {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const actions = useMasterActions()
  const [f, setF] = useState({
    code: maker?.code ?? '',
    name_bn: maker?.name_bn ?? '',
    name_en: maker?.name_en ?? '',
    phone: maker?.phone ?? '',
    email: maker?.email ?? '',
    contact_person: maker?.contact_person ?? '',
    address: maker?.address ?? '',
    licence_no: maker?.licence_no ?? '',
    licence_valid_to: maker?.licence_valid_to ?? '',
  })
  const [seats, setSeats] = useState<number[]>(maker?.seats?.length ? maker.seats : [2, 4])
  const [reactivate, setReactivate] = useState(false)
  const [createAdmin, setCreateAdmin] = useState(true)
  const [message, setMessage] = useState<string | null>(null)
  const toggle = (n: number) =>
    setSeats((s) => (s.includes(n) ? s.filter((x) => x !== n) : [...s, n].sort()))
  const save = async () => {
    setMessage(null)
    try {
      if (maker) {
        await actions.updateManufacturer.mutateAsync({
          id: maker.id,
          body: { ...f, seats, ...(reactivate ? { status: 'ACTIVE' } : {}) },
        })
      } else {
        await actions.createManufacturer.mutateAsync({
          ...f,
          seats,
          create_admin: createAdmin && f.email.trim() !== '',
        })
      }
      toast.success(t('masters.saved'))
      onClose()
    } catch (e) {
      setMessage(apiError(e))
    }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      {open ? (
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('masters.addManufacturer')}</DialogTitle>
            <DialogDescription className="sr-only">
              {t('masters.addManufacturer')}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-3">
            <TextField
              label={t('masters.nameBn')}
              value={f.name_bn}
              onChange={(e) => setF({ ...f, name_bn: e.target.value })}
            />
            <TextField
              label={t('masters.nameEn')}
              value={f.name_en}
              onChange={(e) => setF({ ...f, name_en: e.target.value })}
            />
            <TextField
              label={t('masters.code')}
              hint={t('masters.codeHint')}
              value={f.code}
              onChange={(e) => setF({ ...f, code: e.target.value })}
            />
            <TextField
              label={t('masters.contactPerson')}
              value={f.contact_person}
              onChange={(e) => setF({ ...f, contact_person: e.target.value })}
            />
            <TextField
              label={t('masters.phone')}
              type="tel"
              value={f.phone}
              onChange={(e) => setF({ ...f, phone: e.target.value })}
            />
            <TextField
              label={t('masters.email')}
              type="email"
              value={f.email}
              onChange={(e) => setF({ ...f, email: e.target.value })}
            />
            <TextField
              label={t('masters.address')}
              value={f.address}
              onChange={(e) => setF({ ...f, address: e.target.value })}
            />
            <TextField
              label={t('masters.licence')}
              value={f.licence_no}
              onChange={(e) => setF({ ...f, licence_no: e.target.value })}
            />
            <TextField
              label={t('masters.licenceTo')}
              type="date"
              value={f.licence_valid_to}
              onChange={(e) => setF({ ...f, licence_valid_to: e.target.value })}
            />
            <fieldset className="grid gap-1 border-0 p-0">
              <legend className="text-sm font-medium">{t('masters.allowedSeats')}</legend>
              {[2, 4].map((n) => (
                <label key={n} className="flex min-h-11 items-center gap-2">
                  <input type="checkbox" checked={seats.includes(n)} onChange={() => toggle(n)} />
                  {t('masters.seatsOption', { n })}
                </label>
              ))}
            </fieldset>
            {!maker ? (
              <label className="flex min-h-11 items-center gap-2">
                <input
                  type="checkbox"
                  checked={createAdmin}
                  onChange={(e) => setCreateAdmin(e.target.checked)}
                />
                {t('masters.createAdmin')}
              </label>
            ) : null}
            {maker && maker.status === 'SUSPENDED' ? (
              <label className="flex min-h-11 items-center gap-2">
                <input
                  type="checkbox"
                  checked={reactivate}
                  onChange={(e) => setReactivate(e.target.checked)}
                />
                {t('masters.reactivate')}
              </label>
            ) : null}
            {message ? (
              <p role="alert" className="m-0 text-sm text-bad">
                {message}
              </p>
            ) : null}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={onClose}>
              {t('masters.cancel')}
            </Button>
            <Button
              onClick={() => void save()}
              disabled={
                !f.name_bn.trim() ||
                !f.name_en.trim() ||
                !f.licence_no.trim() ||
                !f.licence_valid_to ||
                seats.length === 0
              }
            >
              {t('masters.save')}
            </Button>
          </DialogFooter>
        </DialogContent>
      ) : null}
    </Dialog>
  )
}

function ModelDialog({
  open,
  onClose,
  makers,
}: {
  open: boolean
  onClose: () => void
  makers: Manufacturer[]
}) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const actions = useMasterActions()
  const [f, setF] = useState({
    manufacturer: '',
    model_name: '',
    passenger_capacity: '4',
    buet_ref: '',
    approved_on: '',
  })
  const [message, setMessage] = useState<string | null>(null)
  const save = async () => {
    setMessage(null)
    try {
      await actions.createModel.mutateAsync({
        ...f,
        passenger_capacity: Number(f.passenger_capacity),
        approved_on: f.approved_on || null,
      })
      toast.success(t('masters.saved'))
      onClose()
    } catch (e) {
      setMessage(apiError(e))
    }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      {open ? (
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('masters.addModel')}</DialogTitle>
            <DialogDescription className="sr-only">{t('masters.addModel')}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3">
            <Field label={t('masters.manufacturer')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={f.manufacturer}
                  onChange={(e) => setF({ ...f, manufacturer: e.target.value })}
                >
                  <option value="">—</option>
                  {makers.map((m) => (
                    <option key={m.id} value={m.id}>
                      {pickLang(m as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <TextField
              label={t('masters.modelName')}
              value={f.model_name}
              onChange={(e) => setF({ ...f, model_name: e.target.value })}
            />
            <Field label={t('masters.capacity')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={f.passenger_capacity}
                  onChange={(e) => setF({ ...f, passenger_capacity: e.target.value })}
                >
                  <option value="2">2</option>
                  <option value="4">4</option>
                </select>
              )}
            </Field>
            <TextField
              label={t('masters.buet')}
              value={f.buet_ref}
              onChange={(e) => setF({ ...f, buet_ref: e.target.value })}
            />
            <TextField
              label={t('masters.approvedOn')}
              type="date"
              value={f.approved_on}
              onChange={(e) => setF({ ...f, approved_on: e.target.value })}
            />
            {message ? (
              <p role="alert" className="m-0 text-sm text-bad">
                {message}
              </p>
            ) : null}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={onClose}>
              {t('masters.cancel')}
            </Button>
            <Button onClick={() => void save()} disabled={!f.manufacturer || !f.model_name.trim()}>
              {t('masters.save')}
            </Button>
          </DialogFooter>
        </DialogContent>
      ) : null}
    </Dialog>
  )
}

/** Settings → Manufacturers & models: the BUET-approved makes and models vehicles can use. */
export default function FleetMastersPage() {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const makers = useManufacturers()
  const models = useModels()
  const actions = useMasterActions()
  const [makerOpen, setMakerOpen] = useState(false)
  const [editing, setEditing] = useState<Manufacturer | null>(null)
  const [modelOpen, setModelOpen] = useState(false)
  const [withdrawing, setWithdrawing] = useState<string | null>(null)
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))

  const makerColumns = makerCol.columns([
    makerCol.display({
      id: 'name',
      header: t('masters.nameEn'),
      cell: ({ row }) => (
        <span className="inline-flex items-center gap-2 font-semibold">
          {pickLang(row.original as unknown as Record<string, unknown>, 'name', lang)}
          <Sample show={row.original.is_sample} />
        </span>
      ),
    }),
    makerCol.display({
      id: 'code',
      header: t('masters.code'),
      cell: ({ row }) => row.original.code || '—',
    }),
    makerCol.display({
      id: 'contact',
      header: t('masters.contactPerson'),
      cell: ({ row }) =>
        [row.original.contact_person, row.original.phone].filter(Boolean).join(' · ') || '—',
    }),
    makerCol.display({
      id: 'licence',
      header: t('masters.licence'),
      cell: ({ row }) => (
        <span className="grid">
          <span>{row.original.licence_no || '—'}</span>
          <span className={row.original.licence_valid ? 'text-muted' : 'text-bad'}>
            {row.original.licence_valid_to
              ? formatDate(row.original.licence_valid_to, lang)
              : t('masters.noLicence')}
          </span>
        </span>
      ),
    }),
    makerCol.display({
      id: 'seats',
      header: t('masters.allowedSeats'),
      cell: ({ row }) => (row.original.seats ?? []).map(digits).join(', ') || '—',
    }),
    makerCol.display({
      id: 'status',
      header: t('masters.status'),
      cell: ({ row }) => (
        <span className="inline-flex items-center gap-2">
          <StatusChip variant={row.original.status === 'ACTIVE' ? 'good' : 'warning'}>
            {t(row.original.status === 'ACTIVE' ? 'masters.active' : 'masters.suspended')}
          </StatusChip>
          <Can perm="settings.fleet_masters_manage">
            <Button size="sm" variant="ghost" onClick={() => setEditing(row.original)}>
              {t('masters.edit')}
            </Button>
          </Can>
        </span>
      ),
    }),
  ])

  const modelColumns = modelCol.columns([
    modelCol.display({
      id: 'maker',
      header: t('masters.manufacturer'),
      cell: ({ row }) =>
        pickLang(row.original as unknown as Record<string, unknown>, 'manufacturer_name', lang),
    }),
    modelCol.display({
      id: 'model',
      header: t('masters.modelName'),
      cell: ({ row }) => (
        <span className="inline-flex items-center gap-2 font-semibold">
          {row.original.model_name}
          <Sample show={row.original.is_sample} />
        </span>
      ),
    }),
    modelCol.display({
      id: 'cap',
      header: t('masters.capacity'),
      cell: ({ row }) => digits(row.original.passenger_capacity),
    }),
    modelCol.display({
      id: 'buet',
      header: t('masters.buet'),
      cell: ({ row }) => row.original.buet_ref || '—',
    }),
    modelCol.display({
      id: 'status',
      header: t('masters.status'),
      cell: ({ row }) => (
        <span className="inline-flex items-center gap-2">
          <StatusChip
            variant={
              row.original.status === 'APPROVED'
                ? 'good'
                : row.original.status === 'PENDING'
                  ? 'warning'
                  : 'critical'
            }
          >
            {t(`masters.modelStatus.${row.original.status}`)}
          </StatusChip>
          {row.original.status === 'APPROVED' ? (
            <Can perm="settings.fleet_masters_manage">
              <Button size="sm" variant="ghost" onClick={() => setWithdrawing(row.original.id)}>
                {t('masters.withdraw')}
              </Button>
            </Can>
          ) : null}
        </span>
      ),
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('masters.title')}
        subtitle={t('masters.subtitle')}
        actions={
          <Can perm="chassis.view">
            <Button asChild variant="outline">
              <Link to="/settings/chassis">{t('chassis.open')}</Link>
            </Button>
          </Can>
        }
      />
      <Tabs defaultValue="manufacturers">
        <TabsList>
          <TabsTrigger value="manufacturers">{t('masters.tabs.manufacturers')}</TabsTrigger>
          <TabsTrigger value="models">{t('masters.tabs.models')}</TabsTrigger>
        </TabsList>
        <TabsContent value="manufacturers" className="grid gap-3">
          <Can perm="settings.fleet_masters_manage">
            <div>
              <Button onClick={() => setMakerOpen(true)}>{t('masters.addManufacturer')}</Button>
            </div>
          </Can>
          <DataTable
            caption={t('masters.tabs.manufacturers')}
            columns={makerColumns}
            data={makers.data ?? []}
            getRowId={(r) => r.id}
            isLoading={makers.isLoading}
            emptyTitle={t('masters.none')}
          />
        </TabsContent>
        <TabsContent value="models" className="grid gap-3">
          <Can perm="settings.fleet_masters_manage">
            <div>
              <Button onClick={() => setModelOpen(true)}>{t('masters.addModel')}</Button>
            </div>
          </Can>
          <DataTable
            caption={t('masters.tabs.models')}
            columns={modelColumns}
            data={models.data ?? []}
            getRowId={(r) => r.id}
            isLoading={models.isLoading}
            emptyTitle={t('masters.none')}
          />
        </TabsContent>
      </Tabs>
      <MakerDialog open={makerOpen} onClose={() => setMakerOpen(false)} />
      <MakerDialog
        key={editing?.id ?? 'none'}
        open={editing !== null}
        maker={editing}
        onClose={() => setEditing(null)}
      />
      <ModelDialog
        open={modelOpen}
        onClose={() => setModelOpen(false)}
        makers={makers.data ?? []}
      />
      {withdrawing ? (
        <ConfirmDialog
          open
          requireReason
          title={t('masters.withdraw')}
          confirmLabel={t('masters.withdraw')}
          onCancel={() => setWithdrawing(null)}
          onConfirm={(reason) => {
            const id = withdrawing
            setWithdrawing(null)
            actions.withdrawModel
              .mutateAsync({ id, reason })
              .then(() => toast.success(t('masters.withdrawn')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </div>
  )
}
