import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useSetChassisSwitch, useTurnAllChassisProtectionOff } from '../api/chassisPolicyApi'
import type { SettingEntry } from '../api/settingsApi'
import { ChassisProtectionBanner } from './ChassisProtectionBanner'
import { greyedOut } from '../lib/chassisSwitches'

const ALWAYS_ON = ['unique', 'used', 'frozen', 'rejected', 'reserved', 'audit'] as const

function SwitchRow({
  entry,
  entries,
  indent,
}: {
  entry: SettingEntry
  entries: SettingEntry[]
  indent: boolean
}) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const set = useSetChassisSwitch()
  const [confirming, setConfirming] = useState(false)
  const on = entry.value === true
  const grey = greyedOut(entry.key, entries)
  // a protection is loosened by unticking it; "allow chassis not in the system" by ticking it
  const loosens = !entry.protection
  const by = lang === 'bn' ? entry.current?.changed_by_name_bn : entry.current?.changed_by_name_en
  const apply = (value: boolean, reason: string) =>
    set
      .mutateAsync({ key: entry.key, value, reason })
      .then(() => toast.success(t('registry.saved')))
      .catch((e: unknown) => toast.error(apiError(e)))
      .finally(() => setConfirming(false))
  return (
    <li
      className={`grid gap-1 rounded-lg border border-line bg-surface p-3 ${indent ? 'ms-6' : ''} ${
        grey ? 'opacity-60' : ''
      }`}
      data-testid={`switch-${entry.key}`}
    >
      <label className="flex items-start gap-3">
        <input
          type="checkbox"
          className="mt-1 size-5"
          checked={on}
          disabled={set.isPending}
          onChange={(e) =>
            e.target.checked === loosens ? setConfirming(true) : void apply(!loosens, '')
          }
        />
        <span className="grid gap-0.5">
          <span className="font-medium">{lang === 'bn' ? entry.label_bn : entry.label_en}</span>
          <span className="text-[12.5px] text-muted">
            {lang === 'bn' ? entry.help_bn : entry.help_en}
          </span>
          {entry.current ? (
            <span className="text-xs text-muted">
              {t('chassisProtection.lastChanged', {
                who: by || '—',
                date: formatDate(entry.current.changed_at, lang),
              })}
            </span>
          ) : null}
        </span>
      </label>
      <ConfirmDialog
        open={confirming}
        title={t(entry.protection ? 'chassisProtection.offTitle' : 'chassisProtection.allowTitle', {
          name: lang === 'bn' ? entry.label_bn : entry.label_en,
        })}
        description={t(
          entry.protection ? 'chassisProtection.offHelp' : 'chassisProtection.allowHelp',
        )}
        requireReason
        destructive
        onConfirm={(reason) => void apply(loosens, reason)}
        onCancel={() => setConfirming(false)}
      >
        <p className="m-0 text-sm">{lang === 'bn' ? entry.help_bn : entry.help_en}</p>
      </ConfirmDialog>
    </li>
  )
}

/** X16: Master Settings → Chassis. Each protection is a tick box; "Allow chassis numbers that are
 * not in the system" is another; one button unticks every protection after a confirm that lists
 * what will stop being checked. The things that can never be switched are listed underneath. */
export function ChassisProtectionPanel({ entries }: { entries: SettingEntry[] }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const turnOff = useTurnAllChassisProtectionOff()
  const [confirming, setConfirming] = useState(false)
  const switches = entries.filter((e) => e.protection)
  const allowUnknown = entries.find((e) => e.key === 'CHASSIS_ALLOW_UNKNOWN')
  const stillOn = switches.filter((e) => e.value === true)
  const name = (e: SettingEntry) => (lang === 'bn' ? e.label_bn : e.label_en)
  if (switches.length === 0) return null
  return (
    <section aria-label={t('chassisProtection.title')} className="grid gap-3">
      <ChassisProtectionBanner link={false} />
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="m-0 text-base font-semibold">{t('chassisProtection.title')}</h3>
        <Button
          size="sm"
          variant="outline"
          className="ms-auto"
          disabled={stillOn.length === 0 || turnOff.isPending}
          onClick={() => setConfirming(true)}
        >
          {t('chassisProtection.turnAllOff')}
        </Button>
      </div>
      <ul className="m-0 grid list-none gap-2 p-0">
        {switches.map((e) => (
          <SwitchRow
            key={e.key}
            entry={e}
            entries={entries}
            indent={e.key === 'CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS'}
          />
        ))}
        {allowUnknown ? (
          <SwitchRow key={allowUnknown.key} entry={allowUnknown} entries={entries} indent={false} />
        ) : null}
      </ul>
      <div className="rounded-lg border border-line bg-surface p-3 text-sm">
        <strong>{t('chassisProtection.alwaysOn')}</strong>
        <ul className="m-0 mt-1 list-disc ps-5 text-muted">
          {ALWAYS_ON.map((k) => (
            <li key={k}>{t(`chassisProtection.always.${k}`)}</li>
          ))}
        </ul>
      </div>
      <ConfirmDialog
        open={confirming}
        title={t('chassisProtection.turnAllOff')}
        description={t('chassisProtection.turnAllOffHelp')}
        requireReason
        destructive
        confirmLabel={t('chassisProtection.turnAllOff')}
        onConfirm={(reason) =>
          void turnOff
            .mutateAsync(reason)
            .then(() => toast.success(t('registry.saved')))
            .catch((e: unknown) => toast.error(apiError(e)))
            .finally(() => setConfirming(false))
        }
        onCancel={() => setConfirming(false)}
      >
        <ul className="m-0 list-disc ps-5 text-sm" data-testid="turn-off-list">
          {stillOn.map((e) => (
            <li key={e.key}>{name(e)}</li>
          ))}
        </ul>
      </ConfirmDialog>
    </section>
  )
}
