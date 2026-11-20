import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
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
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { useAdminZones, useSaveAdminZone } from '../api/geoApi'
import type { AdminZone } from '../types'
import { SourceBadge } from './SourceBadge'

const col = createColumns<AdminZone>()
const BLANK = { number: '', name_bn: '', name_en: '', is_active: true }

/** Administrative zones (DSCC's own divisions): list, create, rename, switch off. */
export function AdminZonesSection() {
  const { t } = useTranslation('geo')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const zones = useAdminZones()
  const [editing, setEditing] = useState<AdminZone | 'new' | null>(null)
  const [form, setForm] = useState(BLANK)
  const [message, setMessage] = useState<string | null>(null)
  const save = useSaveAdminZone(editing && editing !== 'new' ? editing.id : null)

  const open = (target: AdminZone | 'new') => {
    setForm(
      target === 'new'
        ? BLANK
        : {
            number: String(target.number),
            name_bn: target.name_bn,
            name_en: target.name_en,
            is_active: target.is_active ?? true,
          },
    )
    setMessage(null)
    setEditing(target)
  }

  const columns = col.columns([
    col.display({
      id: 'number',
      header: t('admin.number'),
      cell: ({ row }) => formatNumber(row.original.number, lang),
    }),
    col.display({
      id: 'name',
      header: t('layers.columns.name'),
      cell: ({ row }) => pickLang(row.original as unknown as Record<string, unknown>, 'name', lang),
    }),
    col.display({
      id: 'source',
      header: t('layers.columns.source'),
      cell: ({ row }) => (
        <span className="flex flex-wrap gap-1">
          <SourceBadge source={row.original.boundary_source} />
          {row.original.is_active ? null : (
            <StatusChip variant="critical">{t('layers.inactive')}</StatusChip>
          )}
        </span>
      ),
    }),
  ])

  const submit = () => {
    setMessage(null)
    save.mutate(
      {
        number: Number(form.number),
        name_bn: form.name_bn,
        name_en: form.name_en,
        is_active: form.is_active,
      },
      {
        onSuccess: () => {
          setEditing(null)
          toast.success(t('admin.saved'))
        },
        onError: (e) => setMessage(apiError(e)),
      },
    )
  }

  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-3">
        <h3 className="m-0 text-lg font-semibold">{t('admin.title')}</h3>
        <Can perm="settings.geo_manage">
          <Button onClick={() => open('new')}>{t('admin.new')}</Button>
        </Can>
      </div>
      <p className="m-0 text-sm text-muted">{t('admin.note')}</p>
      <DataTable
        caption={t('admin.title')}
        columns={columns}
        data={zones.data ?? []}
        getRowId={(z) => z.id}
        isLoading={zones.isLoading}
        onRowClick={(z) => open(z)}
        emptyTitle={t('admin.empty')}
      />
      <Dialog open={editing !== null} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing === 'new' ? t('admin.new') : t('admin.edit')}</DialogTitle>
            <DialogDescription className="sr-only">{t('admin.title')}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3">
            <TextField
              label={t('admin.number')}
              type="number"
              min={1}
              value={form.number}
              onChange={(e) => setForm({ ...form, number: e.target.value })}
            />
            <TextField
              label={t('layers.form.nameBn')}
              value={form.name_bn}
              onChange={(e) => setForm({ ...form, name_bn: e.target.value })}
            />
            <TextField
              label={t('layers.form.nameEn')}
              value={form.name_en}
              onChange={(e) => setForm({ ...form, name_en: e.target.value })}
            />
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              />
              {t('layers.form.active')}
            </label>
          </div>
          {message ? (
            <p role="alert" className="m-0 text-bad">
              {message}
            </p>
          ) : null}
          <DialogFooter>
            <Button variant="ghost" onClick={() => setEditing(null)}>
              {tc('action.cancel')}
            </Button>
            <Can perm="settings.geo_manage">
              <Button disabled={save.isPending || !form.number} onClick={submit}>
                {t('layers.save')}
              </Button>
            </Can>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  )
}
