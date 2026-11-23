import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useAreas, useUpdateArea, type Area, type AreaBody } from '../api/areaApi'
import { useWards, useZones } from '../api/geoApi'
import { AreaImportDialog } from './AreaImportDialog'
import { WardTextEditor } from './WardTextEditor'

const col = createColumns<Area>()

/** Areas (mahallas) of the wards: search, colour-zone override, per-ward text box, Excel import. */
export function AreasSection() {
  const { t } = useTranslation('geo')
  const lang = useLang()
  const apiError = useApiError()
  const wards = useWards()
  const zones = useZones()
  const [ward, setWard] = useState('')
  const [q, setQ] = useState('')
  const [inactive, setInactive] = useState(false)
  const [editorOpen, setEditorOpen] = useState(false)
  const [importOpen, setImportOpen] = useState(false)
  const areas = useAreas({ q, ward, include_inactive: inactive })
  const update = useUpdateArea()
  const zoneById = new Map((zones.data ?? []).map((z) => [z.id, z]))

  const change = (area: Area, body: AreaBody) =>
    update.mutate(
      { id: area.id, body },
      {
        onSuccess: () => toast.success(t('areas.saved')),
        onError: (e) => toast.error(apiError(e)),
      },
    )

  const columns = col.columns([
    col.display({
      id: 'ward',
      header: t('wards.number'),
      cell: ({ row }) => formatNumber(row.original.ward_number, lang),
    }),
    col.display({
      id: 'en',
      header: t('areas.nameEn'),
      cell: ({ row }) => row.original.name_en,
    }),
    col.display({
      id: 'bn',
      header: t('areas.nameBn'),
      cell: ({ row }) => row.original.name_bn,
    }),
    col.display({
      id: 'zone',
      header: t('areas.zone'),
      cell: ({ row }) => {
        const a = row.original
        const z = zoneById.get(a.effective_op_zone)
        return (
          <Can
            perm="geo.area_manage"
            fallback={
              z ? (
                <ZoneSwatch
                  colour={z.colour_hex}
                  code={z.area_code_bn}
                  className="size-6 text-xs"
                />
              ) : null
            }
          >
            <select
              aria-label={t('areas.zoneOf', { name: a.name_en || a.name_bn })}
              className={`${selectClass} ${a.zone_is_override ? '' : 'text-muted'}`}
              value={a.op_zone_override ?? ''}
              onChange={(e) => change(a, { op_zone_override_id: e.target.value || null })}
            >
              <option value="">{t('areas.defaultZone', { code: a.effective_op_zone_code })}</option>
              {(zones.data ?? []).map((zone) => (
                <option key={zone.id} value={zone.id}>
                  {zone.code} · {pickLang(zone as unknown as Record<string, unknown>, 'name', lang)}
                </option>
              ))}
            </select>
          </Can>
        )
      },
    }),
    col.display({
      id: 'source',
      header: t('areas.source'),
      cell: ({ row }) => t(`areas.sourceValue.${row.original.source}`),
    }),
    col.display({
      id: 'active',
      header: t('areas.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.is_active ? 'good' : 'neutral'}>
          {row.original.is_active ? t('areas.active') : t('areas.inactive')}
        </StatusChip>
      ),
    }),
  ])

  return (
    <section className="grid gap-3">
      <h3 className="m-0 text-lg font-semibold">{t('areas.title')}</h3>
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t('areas.ward')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={ward}
              onChange={(e) => setWard(e.target.value)}
            >
              <option value="">{t('areas.allWards')}</option>
              {(wards.data ?? []).map((w) => (
                <option key={w.id} value={w.id}>
                  {pickLang(w as unknown as Record<string, unknown>, 'name', lang)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('areas.search')}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="min-w-56"
        />
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={inactive}
            onChange={(e) => setInactive(e.target.checked)}
          />
          {t('areas.showInactive')}
        </label>
        <Can perm="geo.area_manage">
          <Button disabled={!ward} onClick={() => setEditorOpen(true)}>
            {t('areas.editList')}
          </Button>
          <Button variant="ghost" onClick={() => setImportOpen(true)}>
            {t('areas.import')}
          </Button>
        </Can>
      </div>
      {!ward ? <p className="m-0 text-[12.5px] text-muted">{t('areas.pickWardHint')}</p> : null}
      <DataTable
        caption={t('areas.title')}
        columns={columns}
        data={areas.data ?? []}
        getRowId={(a) => a.id}
        isLoading={areas.isLoading}
        emptyTitle={t('areas.none')}
        pageSize={50}
      />
      {editorOpen && ward ? (
        <WardTextEditor wardId={ward} onClose={() => setEditorOpen(false)} />
      ) : null}
      {importOpen ? <AreaImportDialog onClose={() => setImportOpen(false)} /> : null}
    </section>
  )
}
