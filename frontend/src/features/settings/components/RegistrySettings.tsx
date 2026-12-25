import type { ModuleCode } from '@/apps/officer/menu'
import { History, Pencil } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import { useMe } from '@/shared/auth/useMe'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import {
  useSettingActions,
  useSettingHistory,
  useSettingsOverview,
  type SettingEntry,
} from '../api/settingsApi'
import { todayDhaka } from '../lib/dates'
import { fromDraft, toDraft, useDisplayValue, valueValid } from '../lib/registryValue'
import { ChangeVersionDialog } from './ChangeVersionDialog'
import { greyedOut } from '../lib/chassisSwitches'
import { ChassisProtectionPanel } from './ChassisProtectionPanel'
import { CityLogoInput } from './CityLogoInput'

/** The typed input of one setting; ``draft`` is the form state, ``onChange`` returns the stored form. */
function ValueInput({
  entry,
  draft,
  onChange,
}: {
  entry: SettingEntry
  draft: string
  onChange: (v: string) => void
}) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const label = lang === 'bn' ? entry.label_bn : entry.label_en
  if (entry.key === 'CITY_LOGO') {
    return <CityLogoInput label={label} draft={draft} onChange={onChange} />
  }
  if (entry.type === 'bool') {
    return (
      <Field label={label}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={draft}
            onChange={(e) => onChange(e.target.value)}
          >
            <option value="true">{t('registry.yes')}</option>
            <option value="false">{t('registry.no')}</option>
          </select>
        )}
      </Field>
    )
  }
  if (entry.type === 'choice') {
    return (
      <Field label={label}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={draft}
            onChange={(e) => onChange(e.target.value)}
          >
            {entry.choices.map((c) => (
              <option key={c} value={c}>
                {t(`registry.choice.${c}`, { defaultValue: c })}
              </option>
            ))}
          </select>
        )}
      </Field>
    )
  }
  if (entry.type === 'json') {
    return (
      <Field label={label} hint={t('registry.listHint')}>
        {(id) => (
          <textarea
            id={id}
            rows={4}
            value={draft}
            onChange={(e) => onChange(e.target.value)}
            className="w-full rounded-md border border-line bg-surface p-2 text-ink"
          />
        )}
      </Field>
    )
  }
  return (
    <TextField
      label={label}
      type={entry.type === 'int' ? 'number' : 'text'}
      inputMode={entry.type === 'int' || entry.type === 'decimal' ? 'numeric' : undefined}
      value={draft}
      onChange={(e) => onChange(e.target.value)}
    />
  )
}

function HistoryDialog({ entry, onClose }: { entry: SettingEntry | null; onClose: () => void }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const show = useDisplayValue()
  const history = useSettingHistory(entry?.key ?? null)
  return (
    <Dialog open={entry !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t('registry.historyTitle')}</DialogTitle>
          <DialogDescription>
            {entry ? (lang === 'bn' ? entry.label_bn : entry.label_en) : ''}
          </DialogDescription>
        </DialogHeader>
        {history.isLoading ? <LoadingState /> : null}
        <ul className="m-0 grid list-none gap-2 p-0">
          {(history.data?.versions ?? []).map((v) => (
            <li key={v.id} className="rounded-md border border-line p-2 text-sm">
              <strong>{entry ? show(entry, v.value) : ''}</strong>
              <span className="block text-muted">
                {formatDate(v.effective_from, lang)} →{' '}
                {v.effective_to ? formatDate(v.effective_to, lang) : t('change.openEnd')}
              </span>
              {v.reason ? <span className="block text-muted">{v.reason}</span> : null}
            </li>
          ))}
        </ul>
      </DialogContent>
    </Dialog>
  )
}

function EditDialog({ entry, onClose }: { entry: SettingEntry; onClose: () => void }) {
  const { t } = useTranslation('settings')
  const me = useMe()
  const actions = useSettingActions(entry.key)
  const [draft, setDraft] = useState(toDraft(entry))
  const value = fromDraft(entry, draft)
  const label = useLang() === 'bn' ? entry.label_bn : entry.label_en
  return (
    <ChangeVersionDialog
      open
      title={t('registry.changeTitle', { name: label })}
      description={t('registry.changeHint')}
      isSuperAdmin={false}
      withReference={false}
      initialDate={todayDhaka()}
      valueValid={valueValid(entry, value)}
      preview={(input) => actions.preview(value, input)}
      submit={(input) => actions.change(value, input)}
      successMessage={t('registry.saved')}
      onClose={onClose}
    >
      <ValueInput entry={entry} draft={draft} onChange={setDraft} />
      <input type="hidden" value={String(me.data?.id ?? '')} readOnly />
    </ChangeVersionDialog>
  )
}

/** The generic settings of one module, rendered from the registry (the API lists only what the
 * user may change). */
export function RegistrySettings({ module }: { module: ModuleCode }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const show = useDisplayValue()
  const overview = useSettingsOverview()
  const [editing, setEditing] = useState<SettingEntry | null>(null)
  const [viewing, setViewing] = useState<SettingEntry | null>(null)
  if (overview.isLoading) return <LoadingState />
  const entries = (overview.data?.settings ?? []).filter((e) => e.module === module && !e.managed)
  const groups = [...new Set(entries.map((e) => e.group))]
  if (entries.length === 0) return <p className="m-0 text-muted">{t('registry.empty')}</p>
  return (
    <div className="grid gap-5">
      {groups.map((group) => (
        <section key={group} aria-label={t(`registry.group.${group}`, { defaultValue: group })}>
          <h3 className="mb-2 mt-0 text-base font-semibold">
            {t(`registry.group.${group}`, { defaultValue: group })}
          </h3>
          {group === 'chassis' ? <ChassisProtectionPanel entries={entries} /> : null}
          <ul className="m-0 grid list-none gap-2 p-0">
            {entries
              .filter(
                (e) => e.group === group && !e.protection && e.key !== 'CHASSIS_ALLOW_UNKNOWN',
              )
              .map((e) => (
                <li
                  key={e.key}
                  className={`grid items-center gap-2 rounded-lg border border-line bg-surface p-3 sm:grid-cols-[1fr_auto] ${
                    group === 'chassis' && greyedOut(e.key, entries) ? 'opacity-60' : ''
                  }`}
                >
                  <div className="grid gap-0.5">
                    <span className="font-medium">{lang === 'bn' ? e.label_bn : e.label_en}</span>
                    {(lang === 'bn' ? e.help_bn : e.help_en) ? (
                      <span className="text-[12.5px] text-muted">
                        {lang === 'bn' ? e.help_bn : e.help_en}
                      </span>
                    ) : null}
                    <span className="flex flex-wrap items-center gap-2 text-sm">
                      <strong data-testid={`value-${e.key}`}>{show(e, e.value)}</strong>
                      {e.next ? (
                        <StatusChip variant="neutral">
                          {t('registry.next', {
                            value: show(e, e.next.value),
                            date: formatDate(e.next.effective_from, lang),
                          })}
                        </StatusChip>
                      ) : null}
                    </span>
                  </div>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" onClick={() => setViewing(e)}>
                      <History aria-hidden className="size-4" /> {t('registry.history')}
                    </Button>
                    <Button size="sm" onClick={() => setEditing(e)}>
                      <Pencil aria-hidden className="size-4" /> {t('registry.change')}
                    </Button>
                  </div>
                </li>
              ))}
          </ul>
        </section>
      ))}
      {editing ? (
        <EditDialog key={editing.key} entry={editing} onClose={() => setEditing(null)} />
      ) : null}
      <HistoryDialog entry={viewing} onClose={() => setViewing(null)} />
    </div>
  )
}
