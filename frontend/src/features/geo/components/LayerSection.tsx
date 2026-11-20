import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { ApiError } from '@/shared/api/errors'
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
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf, EMPTY_COLLECTION, type GeoCollection } from '@/shared/map/geo'
import { GeoJsonLayer } from '@/shared/map/GeoJsonLayer'
import type { LayerKind as MapKind } from '@/shared/map/layerStyle'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useLayerGeoJson, useLayerRows, useSaveLayer, useZones } from '../api/geoApi'
import { parseGeometry, type GeometryKind } from '../geojson'
import type { LayerKind, LayerRow } from '../types'
import { GeoJsonInput } from './GeoJsonInput'
import { SourceBadge } from './SourceBadge'

const col = createColumns<LayerRow>()
const GEOMETRY: Record<LayerKind, GeometryKind> = {
  routes: 'lines',
  'restricted-roads': 'lines',
  'slow-areas': 'polygons',
}
const ENUMS = {
  routes: {
    field: 'status',
    ns: 'layers.route.status',
    values: ['DRAFT', 'APPROVED', 'SUSPENDED'],
  },
  'restricted-roads': {
    field: 'reason',
    ns: 'layers.road.reason',
    values: [
      'NATIONAL_HIGHWAY',
      'EXPRESSWAY',
      'ELEVATED_EXPRESSWAY',
      'BRT_CORRIDOR',
      'MAIN_BUS_ROUTE',
      'DECLARED',
    ],
  },
  'slow-areas': {
    field: 'kind',
    ns: 'layers.slow.kind',
    values: ['SCHOOL', 'HOSPITAL', 'WORSHIP', 'CROWDED'],
  },
} as const
const TITLE = {
  routes: 'layers.route.title',
  'restricted-roads': 'layers.road.title',
  'slow-areas': 'layers.slow.title',
}

type Form = Record<string, string>
const BLANK: Form = {
  code: '',
  name_bn: '',
  name_en: '',
  op_zone_id: '',
  status: 'DRAFT',
  reason: 'DECLARED',
  kind: 'SCHOOL',
  approval_ref: '',
  authority_ref: '',
  speed_limit_kmh: '',
  valid_from: '',
  valid_to: '',
  is_active: 'true',
}

function formFrom(row: LayerRow): Form {
  return {
    ...BLANK,
    code: row.code ?? '',
    name_bn: row.name_bn,
    name_en: row.name_en,
    op_zone_id: row.op_zone ?? '',
    status: row.status ?? 'DRAFT',
    reason: row.reason ?? 'DECLARED',
    kind: row.kind ?? 'SCHOOL',
    approval_ref: row.approval_ref ?? '',
    authority_ref: row.authority_ref ?? '',
    speed_limit_kmh: row.speed_limit_kmh ? String(row.speed_limit_kmh) : '',
    valid_from: row.valid_from ?? '',
    valid_to: row.valid_to ?? '',
    is_active: row.is_active ? 'true' : 'false',
  }
}

/** One layer (routes, restricted roads or slow areas): list, map and a form with GeoJSON input. */
export function LayerSection({ kind }: { kind: LayerKind }) {
  const { t } = useTranslation('geo')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const rows = useLayerRows(kind)
  const shapes = useLayerGeoJson(kind)
  const zones = useZones(kind === 'routes')
  const [editing, setEditing] = useState<LayerRow | 'new' | null>(null)
  const [form, setForm] = useState<Form>(BLANK)
  const [geometryText, setGeometryText] = useState('')
  const [makeValid, setMakeValid] = useState(false)
  const [offerRepair, setOfferRepair] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [showInactive, setShowInactive] = useState(false)
  const save = useSaveLayer(kind, editing && editing !== 'new' ? editing.id : null)
  const enumDef = ENUMS[kind]

  const open = (target: LayerRow | 'new') => {
    setForm(target === 'new' ? BLANK : formFrom(target))
    setGeometryText('')
    setMakeValid(false)
    setOfferRepair(false)
    setMessage(null)
    setEditing(target)
  }
  const set = (key: string) => (value: string) => setForm({ ...form, [key]: value })

  const preview: GeoCollection = useMemo(() => {
    const parsed = geometryText.trim() ? parseGeometry(geometryText, GEOMETRY[kind]) : null
    if (!parsed?.ok) return EMPTY_COLLECTION
    return {
      type: 'FeatureCollection',
      features: [{ type: 'Feature', geometry: parsed.geometry, properties: {} }],
    }
  }, [geometryText, kind])
  const shapesData = shapes.data ?? EMPTY_COLLECTION
  const mapData = preview.features.length ? preview : shapesData
  const bounds = boundsOf(mapData)

  const columns = col.columns([
    ...(kind === 'routes'
      ? [
          col.display({
            id: 'code',
            header: t('layers.columns.code'),
            cell: ({ row }) => <code>{row.original.code}</code>,
          }),
        ]
      : []),
    col.display({
      id: 'name',
      header: t('layers.columns.name'),
      cell: ({ row }) => pickLang(row.original as unknown as Record<string, unknown>, 'name', lang),
    }),
    col.display({
      id: 'type',
      header: t(`layers.columns.${enumDef.field}`),
      cell: ({ row }) =>
        t(`${enumDef.ns}.${String(row.original[enumDef.field])}`, {
          defaultValue: String(row.original[enumDef.field] ?? ''),
        }),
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
  const shownRows = (rows.data ?? []).filter((r) => r.is_active || showInactive)

  const submit = () => {
    setMessage(null)
    const body: Record<string, unknown> = {
      name_bn: form.name_bn,
      name_en: form.name_en,
      [enumDef.field]: form[enumDef.field],
      is_active: form.is_active === 'true',
      make_valid: makeValid,
    }
    if (kind === 'routes') {
      Object.assign(body, { op_zone_id: form.op_zone_id, approval_ref: form.approval_ref })
      if (editing === 'new') body.code = form.code
    }
    if (kind === 'restricted-roads') body.authority_ref = form.authority_ref
    if (kind === 'slow-areas' && form.speed_limit_kmh)
      body.speed_limit_kmh = Number(form.speed_limit_kmh)
    if (kind !== 'slow-areas') {
      body.valid_from = form.valid_from || null
      body.valid_to = form.valid_to || null
    }
    if (geometryText.trim() !== '') {
      const parsed = parseGeometry(geometryText, GEOMETRY[kind])
      if (!parsed.ok) return
      body.geometry = parsed.geometry
    } else if (editing === 'new') {
      return
    }
    save.mutate(body, {
      onSuccess: () => {
        setEditing(null)
        toast.success(t('layers.saved'))
      },
      onError: (e) => {
        setMessage(apiError(e))
        setOfferRepair(e instanceof ApiError && e.code === 'GEOMETRY_INVALID')
      },
    })
  }

  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-3">
        <h3 className="m-0 text-lg font-semibold">{t(TITLE[kind])}</h3>
        <Can perm="settings.geo_manage">
          <Button onClick={() => open('new')}>{t('layers.new')}</Button>
        </Can>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={showInactive}
          onChange={(e) => setShowInactive(e.target.checked)}
        />
        {t('layers.showInactive')}
      </label>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <DataTable
          caption={t(TITLE[kind])}
          columns={columns}
          data={shownRows}
          getRowId={(r) => r.id}
          isLoading={rows.isLoading}
          onRowClick={(r) => open(r)}
          emptyTitle={t('layers.empty')}
        />
        <BaseMap bounds={bounds} label={t('layers.mapLabel')}>
          <GeoJsonLayer kind={kind as MapKind} data={mapData} />
        </BaseMap>
      </div>

      <Dialog open={editing !== null} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{editing === 'new' ? t('layers.new') : t('layers.edit')}</DialogTitle>
            <DialogDescription className="sr-only">{t(TITLE[kind])}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            {kind === 'routes' ? (
              <>
                <TextField
                  label={t('layers.form.code')}
                  value={form.code}
                  disabled={editing !== 'new'}
                  onChange={(e) => set('code')(e.target.value)}
                />
                <Field label={t('layers.form.zone')}>
                  {(id) => (
                    <select
                      id={id}
                      className={selectClass}
                      value={form.op_zone_id}
                      onChange={(e) => set('op_zone_id')(e.target.value)}
                    >
                      <option value="" />
                      {(zones.data ?? []).map((z) => (
                        <option key={z.id} value={z.id}>
                          {z.code} ·{' '}
                          {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
              </>
            ) : null}
            <TextField
              label={t('layers.form.nameBn')}
              value={form.name_bn}
              onChange={(e) => set('name_bn')(e.target.value)}
            />
            <TextField
              label={t('layers.form.nameEn')}
              value={form.name_en}
              onChange={(e) => set('name_en')(e.target.value)}
            />
            <Field label={t(`layers.form.${enumDef.field}`)}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={form[enumDef.field]}
                  onChange={(e) => set(enumDef.field)(e.target.value)}
                >
                  {enumDef.values.map((v) => (
                    <option key={v} value={v}>
                      {t(`${enumDef.ns}.${v}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            {kind === 'routes' ? (
              <TextField
                label={t('layers.form.approval')}
                value={form.approval_ref}
                onChange={(e) => set('approval_ref')(e.target.value)}
              />
            ) : null}
            {kind === 'restricted-roads' ? (
              <TextField
                label={t('layers.form.authority')}
                value={form.authority_ref}
                onChange={(e) => set('authority_ref')(e.target.value)}
              />
            ) : null}
            {kind === 'slow-areas' ? (
              <TextField
                label={t('layers.form.speed')}
                type="number"
                min={1}
                hint={t('layers.form.speedHint')}
                value={form.speed_limit_kmh}
                onChange={(e) => set('speed_limit_kmh')(e.target.value)}
              />
            ) : (
              <>
                <TextField
                  label={t('layers.form.validFrom')}
                  type="date"
                  value={form.valid_from}
                  onChange={(e) => set('valid_from')(e.target.value)}
                />
                <TextField
                  label={t('layers.form.validTo')}
                  type="date"
                  value={form.valid_to}
                  onChange={(e) => set('valid_to')(e.target.value)}
                />
              </>
            )}
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.is_active === 'true'}
              onChange={(e) => set('is_active')(e.target.checked ? 'true' : 'false')}
            />
            {t('layers.form.active')}
          </label>
          <GeoJsonInput
            kind={GEOMETRY[kind]}
            value={geometryText}
            onChange={setGeometryText}
            optional={editing !== 'new'}
          />
          {preview.features.length ? (
            <BaseMap bounds={boundsOf(preview)} label={t('layers.mapLabel')} className="h-[240px]">
              <GeoJsonLayer kind={kind as MapKind} data={preview} />
            </BaseMap>
          ) : null}
          {offerRepair ? (
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={makeValid}
                onChange={(e) => setMakeValid(e.target.checked)}
              />
              {t('geometry.makeValid')}
            </label>
          ) : null}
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
              <Button disabled={save.isPending} onClick={submit}>
                {t('layers.save')}
              </Button>
            </Can>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  )
}
