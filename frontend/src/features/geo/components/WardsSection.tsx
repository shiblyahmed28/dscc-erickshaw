import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { StatusChip } from '@/shared/components/StatusChip'
import { createColumns } from '@/shared/components/dataTableColumns'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf, EMPTY_COLLECTION } from '@/shared/map/geo'
import { GeoJsonLayer } from '@/shared/map/GeoJsonLayer'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useAdminZones, useAssignWards, useWards, useWardsGeoJson, useZones } from '../api/geoApi'
import type { Ward } from '../types'
import { SourceBadge } from './SourceBadge'

const col = createColumns<Ward>()

/** Ward table with bulk "move to zone" and a map highlighting the selection. */
export function WardsSection() {
  const { t } = useTranslation('geo')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const wards = useWards()
  const zones = useZones()
  const adminZones = useAdminZones()
  const shapes = useWardsGeoJson()
  const assign = useAssignWards()
  const [zoneFilter, setZoneFilter] = useState('')
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set())
  const [moveOpen, setMoveOpen] = useState(false)
  const [target, setTarget] = useState('')
  const [message, setMessage] = useState<string | null>(null)

  const shown = useMemo(
    () => (wards.data ?? []).filter((w) => !zoneFilter || w.op_zone_code === zoneFilter),
    [wards.data, zoneFilter],
  )
  const zoneByCode = new Map((zones.data ?? []).map((z) => [z.code, z]))
  const adminName = (id: string | null) => {
    const z = adminZones.data?.find((a) => a.id === id)
    return z ? pickLang(z as unknown as Record<string, unknown>, 'name', lang) : '—'
  }
  const toggle = (id: string) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }
  const allShownSelected = shown.length > 0 && shown.every((w) => selected.has(w.id))
  const toggleAll = () => {
    const next = new Set(selected)
    for (const w of shown) {
      if (allShownSelected) next.delete(w.id)
      else next.add(w.id)
    }
    setSelected(next)
  }

  const columns = col.columns([
    col.display({
      id: 'select',
      header: () => (
        <input
          type="checkbox"
          aria-label={t('wards.selectAll')}
          checked={allShownSelected}
          onChange={toggleAll}
        />
      ),
      cell: ({ row }) => (
        <input
          type="checkbox"
          aria-label={t('wards.selectRow', {
            name: pickLang(row.original as unknown as Record<string, unknown>, 'name', lang),
          })}
          checked={selected.has(row.original.id)}
          onChange={() => toggle(row.original.id)}
        />
      ),
    }),
    col.display({
      id: 'number',
      header: t('wards.number'),
      cell: ({ row }) => formatNumber(row.original.number, lang),
    }),
    col.display({
      id: 'name',
      header: t('wards.name'),
      cell: ({ row }) => pickLang(row.original as unknown as Record<string, unknown>, 'name', lang),
    }),
    col.display({
      id: 'admin',
      header: t('wards.adminZone'),
      cell: ({ row }) => adminName(row.original.admin_zone),
    }),
    col.display({
      id: 'zone',
      header: t('wards.zone'),
      cell: ({ row }) => {
        const z = zoneByCode.get(row.original.op_zone_code)
        return z ? (
          <ZoneSwatch colour={z.colour_hex} code={z.area_code_bn} className="size-6 text-xs" />
        ) : (
          row.original.op_zone_code
        )
      },
    }),
    col.display({
      id: 'assignment',
      header: t('wards.assignment'),
      cell: ({ row }) => (
        <StatusChip
          variant={row.original.assignment_source === 'MAP_JUDGEMENT' ? 'warning' : 'good'}
        >
          {t(`wards.assignmentValue.${row.original.assignment_source}`, {
            defaultValue: row.original.assignment_source,
          })}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'source',
      header: t('wards.source'),
      cell: ({ row }) => <SourceBadge source={row.original.boundary_source} />,
    }),
  ])

  const data = shapes.data ?? EMPTY_COLLECTION
  const visible = {
    ...data,
    features: data.features.filter((f) => !zoneFilter || f.properties.op_zone === zoneFilter),
  }
  const bounds = boundsOf(visible)

  const move = () => {
    setMessage(null)
    assign.mutate(
      { zone: target, wards: [...selected] },
      {
        onSuccess: (r) => {
          setMoveOpen(false)
          setSelected(new Set())
          toast.success(t('wards.moved', { count: formatNumber(r.moved.length, lang) }))
        },
        onError: (e) => setMessage(apiError(e)),
      },
    )
  }

  return (
    <section className="grid gap-3">
      <h3 className="m-0 text-lg font-semibold">{t('wards.title')}</h3>
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t('wards.filter')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={zoneFilter}
              onChange={(e) => setZoneFilter(e.target.value)}
            >
              <option value="">{t('wards.all')}</option>
              {(zones.data ?? []).map((z) => (
                <option key={z.id} value={z.code}>
                  {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Can perm="settings.geo_manage">
          <Button
            disabled={selected.size === 0}
            onClick={() => {
              setTarget('')
              setMessage(null)
              setMoveOpen(true)
            }}
          >
            {t('wards.move')}
          </Button>
        </Can>
        {selected.size > 0 ? (
          <span className="text-sm text-muted">
            {t('wards.selected', { count: formatNumber(selected.size, lang) })}
          </span>
        ) : null}
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <DataTable
          caption={t('wards.title')}
          columns={columns}
          data={shown}
          getRowId={(w) => w.id}
          isLoading={wards.isLoading}
          emptyTitle={t('wards.none')}
        />
        <BaseMap bounds={bounds} label={t('wards.mapLabel')}>
          <GeoJsonLayer kind="wards" data={visible} highlighted={selected} />
        </BaseMap>
      </div>

      <Dialog open={moveOpen} onOpenChange={(o) => !o && setMoveOpen(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('wards.moveTitle')}</DialogTitle>
            <DialogDescription>{t('wards.moveBody')}</DialogDescription>
          </DialogHeader>
          <Field label={t('wards.moveTo')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={target}
                onChange={(e) => setTarget(e.target.value)}
              >
                <option value="" />
                {(zones.data ?? []).map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          {message ? (
            <p role="alert" className="m-0 text-bad">
              {message}
            </p>
          ) : null}
          <DialogFooter>
            <Button variant="ghost" onClick={() => setMoveOpen(false)}>
              {tc('action.cancel')}
            </Button>
            <Button disabled={!target || assign.isPending} onClick={move}>
              {t('wards.moveConfirm')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  )
}
