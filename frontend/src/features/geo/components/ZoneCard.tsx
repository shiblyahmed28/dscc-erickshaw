import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { useUpdateZone, type ZoneBody } from '../api/geoApi'
import type { OpZone } from '../types'
import { ColourField } from './ColourField'

/** One operating zone: names, colour (with contrast check), quota + approval reference. */
export function ZoneCard({ zone }: { zone: OpZone }) {
  const { t } = useTranslation('geo')
  const lang = useLang()
  const apiError = useApiError()
  const update = useUpdateZone(zone.id)
  const [form, setForm] = useState({
    name_bn: zone.name_bn,
    name_en: zone.name_en,
    colour_hex: zone.colour_hex,
    zone_number: zone.zone_number == null ? '' : String(zone.zone_number),
    area_code_bn: zone.area_code_bn,
    area_code_en: zone.area_code_en,
    quota: zone.quota === null ? '' : String(zone.quota),
    quota_approval_ref: zone.quota_approval_ref,
  })
  const [message, setMessage] = useState<string | null>(null)
  const set = (key: keyof typeof form) => (value: string) => setForm({ ...form, [key]: value })

  const save = () => {
    const body: ZoneBody = {}
    if (form.name_bn !== zone.name_bn) body.name_bn = form.name_bn
    if (form.name_en !== zone.name_en) body.name_en = form.name_en
    if (form.colour_hex !== zone.colour_hex) body.colour_hex = form.colour_hex
    if (form.area_code_bn !== zone.area_code_bn) body.area_code_bn = form.area_code_bn
    if (form.area_code_en !== zone.area_code_en) body.area_code_en = form.area_code_en
    const number = form.zone_number.trim() === '' ? null : Number(form.zone_number)
    if (number !== (zone.zone_number ?? null)) body.zone_number = number
    const quota = form.quota.trim() === '' ? null : Number(form.quota)
    if (quota !== zone.quota) {
      body.quota = quota
      body.quota_approval_ref = form.quota_approval_ref
    }
    setMessage(null)
    // mutateAsync: the card is re-created when the refreshed zone arrives, so a callback passed to
    // `mutate` could be dropped before it shows the confirmation
    update.mutateAsync(body).then(
      () => toast.success(t('zones.saved')),
      (e: unknown) => setMessage(apiError(e)),
    )
  }

  return (
    <article
      aria-label={zone.code}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <header className="flex flex-wrap items-center gap-3">
        <ZoneSwatch colour={zone.colour_hex} code={zone.area_code_bn} />
        <div className="grow">
          <h4 className="m-0 text-base font-semibold">
            {zone.code} · {t('zones.areaCode')} {zone.area_code_bn}/{zone.area_code_en}
          </h4>
          <p className="m-0 text-[12.5px] text-muted">
            {t('zones.wardCount', { count: formatNumber(zone.ward_count ?? 0, lang) })}
          </p>
        </div>
        {zone.is_sample ? <StatusChip variant="warning">{t('sample')}</StatusChip> : null}
      </header>
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={t('zones.nameBn')}
          value={form.name_bn}
          onChange={(e) => set('name_bn')(e.target.value)}
        />
        <TextField
          label={t('zones.nameEn')}
          value={form.name_en}
          onChange={(e) => set('name_en')(e.target.value)}
        />
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label={t('zones.zoneNumber')}
          type="number"
          min={1}
          value={form.zone_number}
          onChange={(e) => set('zone_number')(e.target.value)}
        />
        <TextField
          label={t('zones.areaCodeBn')}
          maxLength={4}
          value={form.area_code_bn}
          onChange={(e) => set('area_code_bn')(e.target.value)}
        />
        <TextField
          label={t('zones.areaCodeEn')}
          maxLength={4}
          value={form.area_code_en}
          onChange={(e) => set('area_code_en')(e.target.value)}
        />
      </div>
      <ColourField
        value={form.colour_hex}
        onChange={set('colour_hex')}
        areaBn={zone.area_code_bn}
        areaEn={zone.area_code_en}
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={t('zones.quota')}
          type="number"
          min={0}
          value={form.quota}
          onChange={(e) => set('quota')(e.target.value)}
        />
        <TextField
          label={t('zones.quotaRef')}
          hint={t('zones.quotaRefHint')}
          value={form.quota_approval_ref}
          onChange={(e) => set('quota_approval_ref')(e.target.value)}
        />
      </div>
      {message ? (
        <p role="alert" className="m-0 rounded-md border border-bad p-2 text-bad">
          {message}
        </p>
      ) : null}
      <p className="m-0 text-[12.5px] text-muted">{t('zones.derived')}</p>
      <Can perm="settings.geo_manage">
        <div>
          <Button onClick={save} disabled={update.isPending}>
            {t('zones.save')}
          </Button>
        </div>
      </Can>
    </article>
  )
}
