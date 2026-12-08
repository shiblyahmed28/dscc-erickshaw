import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { PersonPicker } from '@/features/person/components/PersonPicker'
import type { PersonRow } from '@/features/person/types'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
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
import { useVehicleActions } from '../api/vehicleApi'
import type { Shift } from '../types'

const SHIFTS: Shift[] = ['DAY', 'NIGHT', 'FULL']

function Inner({ vehicleId, onClose }: { vehicleId: string; onClose: () => void }) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const actions = useVehicleActions(vehicleId)
  const [driver, setDriver] = useState<PersonRow | null>(null)
  const [shift, setShift] = useState<Shift>('DAY')
  const [start, setStart] = useState('')
  const [message, setMessage] = useState<string | null>(null)

  const submit = async () => {
    if (!driver) return
    setMessage(null)
    try {
      await actions.assignDriver.mutateAsync({
        driver_person: driver.id,
        shift,
        ...(start ? { start } : {}),
      })
      toast.success(t('assign.assigned'))
      onClose()
    } catch (e) {
      setMessage(apiError(e)) // the server's bn/en conflict message
    }
  }

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>{t('assign.driverTitle')}</DialogTitle>
        <DialogDescription className="sr-only">{t('assign.driverTitle')}</DialogDescription>
      </DialogHeader>
      <div className="grid gap-3">
        {driver ? (
          <p className="m-0 flex items-center gap-2">
            <strong>{pickLang(driver as unknown as Record<string, unknown>, 'name', lang)}</strong>
            <Button variant="ghost" size="sm" onClick={() => setDriver(null)}>
              {t('form.ownerChange')}
            </Button>
          </p>
        ) : (
          <PersonPicker
            label={t('assign.driverSearch')}
            kind="persons"
            onPick={setDriver}
            emptyText={t('assign.noDrivers')}
          />
        )}
        <Field label={t('assign.shift')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={shift}
              onChange={(e) => setShift(e.target.value as Shift)}
            >
              {SHIFTS.map((s) => (
                <option key={s} value={s}>
                  {t(`shift.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('assign.start')}
          type="date"
          value={start}
          onChange={(e) => setStart(e.target.value)}
        />
        {message ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {message}
          </p>
        ) : null}
      </div>
      <DialogFooter>
        <Button variant="outline" onClick={onClose}>
          {t('form.cancel')}
        </Button>
        <Button onClick={() => void submit()} disabled={!driver || actions.assignDriver.isPending}>
          {t('assign.submit')}
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

export function AssignDriverDialog({
  vehicleId,
  open,
  onClose,
}: {
  vehicleId: string
  open: boolean
  onClose: () => void
}) {
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      {open ? <Inner vehicleId={vehicleId} onClose={onClose} /> : null}
    </Dialog>
  )
}
