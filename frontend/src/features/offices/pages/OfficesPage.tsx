import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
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
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useAdminZones, useZones } from '@/features/geo/api/geoApi'
import { useOffices, useSaveOffice, type OfficeBody } from '@/features/iam/api/iamApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import type { Office } from '@/features/iam/types'

const col = createColumns<Office>()
const TYPES = ['HQ', 'ZONAL', 'WARD', 'COUNTER', 'INSPECTION'] as const
const BLANK: OfficeBody = {
  code: '',
  name_bn: '',
  name_en: '',
  office_type: 'COUNTER',
  address_bn: '',
  address_en: '',
  phone: '',
  op_zone: null,
  admin_zone: null,
  is_active: true,
}

export default function OfficesPage() {
  const { t } = useTranslation('iam')
  const { t: tc } = useTranslation('common')
  const { t: tg } = useTranslation('geo')
  const lang = useLang()
  const apiError = useApiError()
  const q = useOffices()
  const zones = useZones()
  const adminZones = useAdminZones()
  const [editing, setEditing] = useState<Office | 'new' | null>(null)
  const [form, setForm] = useState<OfficeBody>(BLANK)
  const [message, setMessage] = useState<string | null>(null)
  const save = useSaveOffice(editing && editing !== 'new' ? editing.id : null)

  const open = (target: Office | 'new') => {
    setMessage(null)
    setForm(
      target === 'new'
        ? BLANK
        : {
            code: target.code,
            name_bn: target.name_bn,
            name_en: target.name_en,
            office_type: target.office_type,
            address_bn: target.address_bn,
            address_en: target.address_en,
            phone: target.phone,
            op_zone: target.op_zone ?? null,
            admin_zone: target.admin_zone ?? null,
            is_active: target.is_active,
          },
    )
    setEditing(target)
  }
  const set = <K extends keyof OfficeBody>(key: K, value: OfficeBody[K]) =>
    setForm({ ...form, [key]: value })

  const columns = col.columns([
    col.display({
      id: 'code',
      header: t('offices.columns.code'),
      cell: ({ row }) => <code className="text-[12.5px]">{row.original.code}</code>,
    }),
    col.display({
      id: 'name',
      header: t('offices.columns.name'),
      cell: ({ row }) => (
        <span>
          {pickLang(row.original as unknown as Record<string, unknown>, 'name', lang)}{' '}
          {row.original.is_sample ? (
            <StatusChip variant="warning">{t('offices.sample')}</StatusChip>
          ) : null}
        </span>
      ),
    }),
    col.display({
      id: 'type',
      header: t('offices.columns.type'),
      cell: ({ row }) => t(`offices.type.${row.original.office_type}`),
    }),
    col.display({
      id: 'phone',
      header: t('offices.columns.phone'),
      cell: ({ row }) => row.original.phone || '—',
    }),
    col.display({
      id: 'status',
      header: t('offices.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.is_active ? 'good' : 'critical'}>
          {t(row.original.is_active ? 'status.active' : 'status.inactive')}
        </StatusChip>
      ),
    }),
  ])

  const submit = () => {
    const { code, op_zone, admin_zone, ...rest } = form
    // the API names the zone fields `*_id` on update and the plain names on create
    const body =
      editing === 'new'
        ? form
        : { ...rest, op_zone_id: op_zone ?? null, admin_zone_id: admin_zone ?? null }
    save.mutate(body as Partial<OfficeBody>, {
      onSuccess: () => {
        setEditing(null)
        toast.success(t('offices.saved'))
      },
      onError: (e) => setMessage(apiError(e)),
    })
    void code
  }

  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('offices.title')}
        subtitle={t('offices.subtitle')}
        actions={
          <Can perm="settings.geo_manage">
            <Button onClick={() => open('new')}>{t('offices.new')}</Button>
          </Can>
        }
      />
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('offices.title')}
          columns={columns}
          data={q.data ?? []}
          getRowId={(r) => r.id}
          isLoading={q.isLoading}
          onRowClick={(r) => open(r)}
          emptyTitle={t('offices.empty')}
        />
      )}
      <Dialog open={editing !== null} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing === 'new' ? t('offices.new') : t('offices.edit')}</DialogTitle>
            <DialogDescription className="sr-only">{t('offices.edit')}</DialogDescription>
          </DialogHeader>
          {message ? (
            <p role="alert" className="m-0 text-bad">
              {message}
            </p>
          ) : null}
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField
              label={t('offices.form.code')}
              value={form.code}
              disabled={editing !== 'new'}
              onChange={(e) => set('code', e.target.value)}
            />
            <Field label={t('offices.form.type')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={form.office_type}
                  onChange={(e) => set('office_type', e.target.value as OfficeBody['office_type'])}
                >
                  {TYPES.map((x) => (
                    <option key={x} value={x}>
                      {t(`offices.type.${x}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <TextField
              label={t('offices.form.nameBn')}
              value={form.name_bn}
              onChange={(e) => set('name_bn', e.target.value)}
            />
            <TextField
              label={t('offices.form.nameEn')}
              value={form.name_en}
              onChange={(e) => set('name_en', e.target.value)}
            />
            <TextField
              label={t('offices.form.addressBn')}
              value={form.address_bn ?? ''}
              onChange={(e) => set('address_bn', e.target.value)}
            />
            <TextField
              label={t('offices.form.addressEn')}
              value={form.address_en ?? ''}
              onChange={(e) => set('address_en', e.target.value)}
            />
            <TextField
              label={t('offices.form.phone')}
              value={form.phone ?? ''}
              onChange={(e) => set('phone', e.target.value)}
            />
            <Field label={tg('offices.opZone')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={form.op_zone ?? ''}
                  onChange={(e) => set('op_zone', e.target.value || null)}
                >
                  <option value="">{tg('offices.none')}</option>
                  {(zones.data ?? []).map((z) => (
                    <option key={z.id} value={z.id}>
                      {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={tg('offices.adminZone')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={form.admin_zone ?? ''}
                  onChange={(e) => set('admin_zone', e.target.value || null)}
                >
                  <option value="">{tg('offices.none')}</option>
                  {(adminZones.data ?? []).map((z) => (
                    <option key={z.id} value={z.id}>
                      {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <label className="flex min-h-11 items-center gap-2 self-end">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => set('is_active', e.target.checked)}
              />
              {t('offices.form.active')}
            </label>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setEditing(null)}>
              {tc('action.cancel')}
            </Button>
            <Can perm="settings.geo_manage">
              <Button disabled={save.isPending} onClick={submit}>
                {t('form.save')}
              </Button>
            </Can>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
