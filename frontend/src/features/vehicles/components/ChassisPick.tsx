import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useChassisList } from '@/features/chassis/api/chassisApi'
import type { Chassis } from '@/features/chassis/types'
import { TextField } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

interface Props {
  picked: Chassis | null
  onPick: (c: Chassis | null) => void
}

/** A new vehicle takes its numbers and details from an approved, free chassis record: search it
 * here and pick it (nothing is typed). */
export function ChassisPick({ picked, onPick }: Props) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const [q, setQ] = useState('')
  const list = useChassisList({ q, manufacturer: '', status: 'AVAILABLE' }, 1)
  const rows = (list.data?.results ?? []).filter((c) => c.approval_status === 'APPROVED')

  if (picked) {
    return (
      <p className="m-0 flex flex-wrap items-center gap-3" data-testid="chassis-picked">
        <span>
          {t('form.chassisPicked')}{' '}
          <span dir="ltr" className="font-mono text-xs">
            {picked.chassis_no} · {picked.motor_no}
          </span>
        </span>
        <Button type="button" variant="outline" onClick={() => onPick(null)}>
          {t('form.chassisChange')}
        </Button>
      </p>
    )
  }
  return (
    <div className="grid gap-2">
      <TextField
        label={t('form.chassisSearch')}
        value={q}
        onChange={(e) => setQ(e.target.value)}
        dir="ltr"
      />
      {rows.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('form.chassisNone')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {rows.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                className="min-h-11 w-full rounded-lg border border-line px-3 text-start hover:bg-surface-2"
                onClick={() => onPick(c)}
              >
                <span dir="ltr" className="font-mono text-xs">
                  {c.chassis_no} · {c.motor_no}
                </span>{' '}
                <span className="text-sm text-muted">
                  {pickLang(c as unknown as Record<string, unknown>, 'manufacturer_name', lang)}{' '}
                  {c.model}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
