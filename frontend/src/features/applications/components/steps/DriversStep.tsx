import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Field, selectClass } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import { StatusChip } from '@/shared/components/StatusChip'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { PersonEntry, type PersonBlock } from '../PersonEntry'
import { StepMessages } from '../Messages'
import type { StepProps } from '../StepContext'

type Entry = {
  shift: string
  who: 'owner' | 'existing' | 'new'
  summary?: PersonBlock['summary']
} & Record<string, unknown>
const SHIFTS = ['DAY', 'NIGHT', 'FULL']

/** Up to two drivers: one day and one night, or one full-day driver; the owner may be a driver. */
export function DriversStep({ value, info, saving, onChange }: StepProps) {
  const { t } = useTranslation('applications')
  const { t: tf } = useTranslation('fleet')
  const lang = useLang()
  const entries = ((value.drivers as Entry[] | undefined) ?? []).map((e) => ({ ...e }))
  const [shift, setShift] = useState('DAY')
  const [who, setWho] = useState<'owner' | 'other'>('owner')
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))
  const save = (next: Entry[]) => onChange({ drivers: next }, { save: true })
  // the shift to add: what was picked if it is still free, else the first free one
  const free = SHIFTS.filter((s) => !entries.some((e) => e.shift === s))
  const current = free.includes(shift) ? shift : (free[0] ?? shift)

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">{t('drivers.hint')}</p>
      {entries.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('drivers.none')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('drivers.title')}>
          {entries.map((e, i) => {
            const s = e.summary as
              | { name_bn: string; name_en: string; nid_masked: string; age: number | null }
              | undefined
            return (
              <li
                key={`${e.shift}-${i}`}
                className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
              >
                <StatusChip variant="neutral">{tf(`shift.${e.shift}`)}</StatusChip>
                <span className="font-semibold">
                  {e.who === 'owner'
                    ? t('drivers.owner')
                    : lang === 'bn'
                      ? s?.name_bn
                      : s?.name_en || s?.name_bn}
                </span>
                {s ? (
                  <span dir="ltr" className="font-mono text-xs text-muted">
                    {digits(s.nid_masked) || '—'}
                  </span>
                ) : null}
                <Button
                  variant="ghost"
                  size="sm"
                  className="ms-auto"
                  onClick={() => save(entries.filter((_, j) => j !== i))}
                >
                  {t('drivers.remove')}
                </Button>
              </li>
            )
          })}
        </ul>
      )}

      {entries.length < 2 && !entries.some((e) => e.shift === 'FULL') ? (
        <section
          className="grid gap-3 rounded-xl border border-line bg-surface p-4"
          aria-label={t('drivers.add')}
        >
          <h3 className="m-0 text-sm font-semibold">{t('drivers.add')}</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t('drivers.shift')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={shift}
                  onChange={(e) => setShift(e.target.value)}
                >
                  {SHIFTS.filter((s) => !entries.some((e) => e.shift === s)).map((s) => (
                    <option key={s} value={s}>
                      {tf(`shift.${s}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t('drivers.who')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={who}
                  onChange={(e) => setWho(e.target.value as 'owner' | 'other')}
                >
                  <option value="owner">{t('drivers.owner')}</option>
                  <option value="other">
                    {t('drivers.existingP')} / {t('drivers.newP')}
                  </option>
                </select>
              )}
            </Field>
          </div>
          {who === 'owner' ? (
            <div>
              <Button
                disabled={saving}
                onClick={() => save([...entries, { shift: current, who: 'owner' }])}
              >
                {t('drivers.use')}
              </Button>
            </div>
          ) : (
            <PersonEntry
              value={undefined}
              saving={saving}
              onChange={(block) => {
                if (!block) return
                const row: Entry = { shift: current, who: block.mode as 'existing' | 'new' }
                if (block.mode === 'existing') row.person_id = block.person_id
                else row.person = block.person
                save([...entries, row])
              }}
            />
          )}
        </section>
      ) : null}
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}
