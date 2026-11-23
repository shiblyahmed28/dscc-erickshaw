import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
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
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useReplaceBattery, useVehicleBatteries } from '../api/chassisApi'
import { batteryBody, EMPTY_BATTERY } from '../types'
import { BatteryFields } from './BatteryFields'

function ReplaceDialog({ vehicleId, onClose }: { vehicleId: string; onClose: () => void }) {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const replace = useReplaceBattery(vehicleId)
  const [battery, setBattery] = useState(EMPTY_BATTERY)
  const [reason, setReason] = useState('')
  const [on, setOn] = useState('')
  const [message, setMessage] = useState<string | null>(null)

  const submit = async () => {
    setMessage(null)
    try {
      await replace.mutateAsync({
        ...batteryBody(battery),
        reason,
        ...(on ? { installed_on: on } : {}),
      })
      toast.success(t('battery.replaced'))
      onClose()
    } catch (e) {
      setMessage(apiError(e))
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{t('battery.replace')}</DialogTitle>
          <DialogDescription>{t('battery.replaceHint')}</DialogDescription>
        </DialogHeader>
        <TextField
          label={t('battery.reason')}
          value={reason}
          maxLength={200}
          onChange={(e) => setReason(e.target.value)}
        />
        <TextField
          label={t('battery.installedOn')}
          type="date"
          hint={t('battery.installedOnHint')}
          value={on}
          onChange={(e) => setOn(e.target.value)}
        />
        <BatteryFields value={battery} onChange={setBattery} />
        {message ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {message}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            {t('masters.cancel')}
          </Button>
          <Button disabled={!reason.trim() || replace.isPending} onClick={() => void submit()}>
            {t('battery.replaceSave')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** The batteries a vehicle has carried, newest first, and the "Replace battery" action. */
export function BatteryHistory({ vehicleId }: { vehicleId: string }) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const q = useVehicleBatteries(vehicleId)
  const [replacing, setReplacing] = useState(false)
  const rows = q.data ?? []

  return (
    <div className="grid gap-3">
      <Can perm="vehicle.manage">
        <div>
          <Button variant="outline" onClick={() => setReplacing(true)}>
            {t('battery.replace')}
          </Button>
        </div>
      </Can>
      {rows.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('battery.none')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('battery.history')}>
          {rows.map((r) => (
            <li
              key={r.id}
              data-testid="battery-row"
              className="grid gap-1 rounded-lg border border-line p-3 text-sm"
            >
              <span className="flex flex-wrap items-center gap-2 font-semibold">
                {t(`battery.types.${r.battery.type}`)} × {formatNumber(r.battery.count, lang)}
                {r.battery.brand ? ` · ${r.battery.brand}` : ''}
                {r.is_current ? (
                  <StatusChip variant="good">{t('battery.current')}</StatusChip>
                ) : null}
              </span>
              <span className="text-muted">
                {formatDate(r.installed_on, lang)} →{' '}
                {r.removed_on ? formatDate(r.removed_on, lang) : t('battery.present')}
                {r.reason ? ` · ${r.reason}` : ''}
              </span>
            </li>
          ))}
        </ul>
      )}
      {replacing ? (
        <ReplaceDialog vehicleId={vehicleId} onClose={() => setReplacing(false)} />
      ) : null}
    </div>
  )
}
