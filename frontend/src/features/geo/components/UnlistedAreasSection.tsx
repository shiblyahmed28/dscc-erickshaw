import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import { StatusChip } from '@/shared/components/StatusChip'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { selectClass, TextField } from '@/features/iam/components/fields'
import {
  useAddUnlisted,
  useDismissUnlisted,
  useUnlistedAreas,
  type UnlistedArea,
} from '../api/areaApi'
import { useWards } from '../api/geoApi'

function Row({ item }: { item: UnlistedArea }) {
  const { t } = useTranslation('geo')
  const lang = useLang()
  const apiError = useApiError()
  const wards = useWards()
  const add = useAddUnlisted(item.id)
  const dismiss = useDismissUnlisted(item.id)
  const [ward, setWard] = useState(item.ward ?? '')
  const [en, setEn] = useState(item.text)
  const [bn, setBn] = useState('')
  const pending = item.status === 'PENDING'
  const fail = (e: unknown) => toast.error(apiError(e))
  return (
    <li className="grid gap-2 rounded-md border border-line p-3 sm:grid-cols-[1fr_auto]">
      <div className="grid gap-2 sm:grid-cols-4">
        <select
          aria-label={t('areas.ward')}
          className={selectClass}
          disabled={!pending}
          value={ward}
          onChange={(e) => setWard(e.target.value)}
        >
          <option value="" />
          {(wards.data ?? []).map((w) => (
            <option key={w.id} value={w.id}>
              {pickLang(w as unknown as Record<string, unknown>, 'name', lang)}
            </option>
          ))}
        </select>
        <TextField
          label={t('areas.nameEn')}
          value={en}
          disabled={!pending}
          onChange={(e) => setEn(e.target.value)}
        />
        <TextField
          label={t('areas.nameBn')}
          value={bn}
          disabled={!pending}
          onChange={(e) => setBn(e.target.value)}
        />
        <p className="m-0 self-end text-sm text-muted">{item.source_ref}</p>
      </div>
      {pending ? (
        <div className="flex items-end gap-2">
          <Button
            disabled={!ward || add.isPending}
            onClick={() =>
              add.mutate(
                { ward, name_en: en, name_bn: bn },
                { onSuccess: () => toast.success(t('areas.addedToList')), onError: fail },
              )
            }
          >
            {t('areas.addToList')}
          </Button>
          <Button
            variant="ghost"
            disabled={dismiss.isPending}
            onClick={() => dismiss.mutate(undefined, { onError: fail })}
          >
            {t('areas.dismiss')}
          </Button>
        </div>
      ) : (
        <StatusChip variant="neutral">{t(`areas.unlistedStatus.${item.status}`)}</StatusChip>
      )}
    </li>
  )
}

/** "Unlisted areas": texts typed under Other, waiting for an officer to add them to a ward. */
export function UnlistedAreasSection() {
  const { t } = useTranslation('geo')
  const [status, setStatus] = useState('PENDING')
  const items = useUnlistedAreas(status)
  return (
    <section className="grid gap-3">
      <h3 className="m-0 text-lg font-semibold">{t('areas.unlistedTitle')}</h3>
      <select
        aria-label={t('areas.status')}
        className={`${selectClass} max-w-xs`}
        value={status}
        onChange={(e) => setStatus(e.target.value)}
      >
        {['PENDING', 'ADDED', 'DISMISSED'].map((s) => (
          <option key={s} value={s}>
            {t(`areas.unlistedStatus.${s}`)}
          </option>
        ))}
      </select>
      {(items.data ?? []).length === 0 ? (
        <p className="m-0 text-muted">{t('areas.unlistedNone')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {(items.data ?? []).map((i) => (
            <Row key={i.id} item={i} />
          ))}
        </ul>
      )}
    </section>
  )
}
