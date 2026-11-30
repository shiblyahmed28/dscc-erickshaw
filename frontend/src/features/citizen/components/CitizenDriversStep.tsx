import { useTranslation } from 'react-i18next'
import { TextField } from '@/features/iam/components/fields'
import { selectClass, Field } from '@/features/iam/components/fields'
import { StepMessages } from '@/features/applications/components/Messages'
import type { StepProps } from '@/features/applications/components/StepContext'
import { GENDERS } from '@/features/person/types'
import { NidInput } from '@/shared/components/NidInput'
import { Button } from '@/shared/components/ui/button'

type Entry = {
  shift: string
  who: 'owner' | 'new' | 'existing'
  person?: Record<string, string>
  summary?: { name_bn: string; name_en: string }
}

const SHIFTS = ['DAY', 'NIGHT', 'FULL'] as const
const MAX = 2

/**
 * Drivers are optional online. "I will drive it myself" adds the owner (the applicant) as a driver;
 * up to two other drivers are described by name, date of birth, mobile and NID (nothing is looked
 * up: a citizen never sees other people's records).
 */
export function CitizenDriversStep({ value, info, saving, onChange }: StepProps) {
  const { t } = useTranslation('citizen')
  const { t: tf } = useTranslation('fleet')
  const { t: tp } = useTranslation('person')
  const drivers = (value.drivers as Entry[] | undefined) ?? []
  const self = drivers.find((d) => d.who === 'owner')
  const others = drivers.filter((d) => d.who !== 'owner')
  const send = (next: Entry[], save = false) => onChange({ drivers: next }, { save })
  const freeShift = (list: Entry[]) => SHIFTS.find((s) => !list.some((d) => d.shift === s)) ?? 'DAY'
  const patch = (index: number, change: Partial<Entry> & { person?: Record<string, string> }) =>
    send(drivers.map((d, i) => (i === index ? { ...d, ...change } : d)))

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">{t('drivers.hint')}</p>
      <label className="flex min-h-11 items-center gap-2 rounded-xl border border-line bg-surface p-3">
        <input
          type="checkbox"
          checked={Boolean(self)}
          disabled={saving || (!self && drivers.length >= MAX)}
          onChange={(e) =>
            send(
              e.target.checked
                ? [...drivers, { shift: freeShift(drivers), who: 'owner' }]
                : drivers.filter((d) => d.who !== 'owner'),
              true,
            )
          }
        />
        {t('drivers.myself')}
      </label>

      {drivers.map((d, index) =>
        d.who === 'owner' ? null : (
          <fieldset
            key={index}
            className="grid gap-3 rounded-xl border border-line bg-surface p-3"
            aria-label={t('drivers.driverN', { n: index + 1 })}
          >
            <legend className="px-1 text-sm font-semibold">
              {t('drivers.driverN', { n: others.indexOf(d) + 1 })}
            </legend>
            <Field label={t('drivers.shift')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={d.shift}
                  onChange={(e) => patch(index, { shift: e.target.value })}
                >
                  {SHIFTS.map((s) => (
                    <option key={s} value={s}>
                      {tf(`shift.${s}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <TextField
              label={t('drivers.nameBn')}
              value={d.person?.name_bn ?? ''}
              onChange={(e) => patch(index, { person: { ...d.person, name_bn: e.target.value } })}
            />
            <TextField
              label={t('drivers.nameEn')}
              value={d.person?.name_en ?? ''}
              onChange={(e) => patch(index, { person: { ...d.person, name_en: e.target.value } })}
            />
            <TextField
              label={t('drivers.dob')}
              type="date"
              value={d.person?.date_of_birth ?? ''}
              onChange={(e) =>
                patch(index, { person: { ...d.person, date_of_birth: e.target.value } })
              }
            />
            <Field label={tp('form.gender')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={d.person?.gender ?? ''}
                  onChange={(e) =>
                    patch(index, { person: { ...d.person, gender: e.target.value } })
                  }
                >
                  <option value="">—</option>
                  {GENDERS.map((g) => (
                    <option key={g} value={g}>
                      {tp(`gender.${g}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <TextField
              label={t('drivers.mobile')}
              inputMode="tel"
              value={d.person?.mobile ?? ''}
              onChange={(e) => patch(index, { person: { ...d.person, mobile: e.target.value } })}
            />
            <NidInput
              label={t('drivers.nid')}
              value={d.person?.nid ?? ''}
              onValueChange={(v) => patch(index, { person: { ...d.person, nid: v } })}
            />
            <Button
              variant="ghost"
              className="justify-self-start"
              onClick={() =>
                send(
                  drivers.filter((_, i) => i !== index),
                  true,
                )
              }
            >
              {t('drivers.remove')}
            </Button>
          </fieldset>
        ),
      )}

      {drivers.length < MAX ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          onClick={() => send([...drivers, { shift: freeShift(drivers), who: 'new', person: {} }])}
        >
          {t('drivers.add')}
        </Button>
      ) : null}
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}
