import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { usePlaces } from '@/features/garages/api/placeApi'
import { Field, selectClass } from '@/features/iam/components/fields'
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

function Inner({ vehicleId, onClose }: { vehicleId: string; onClose: () => void }) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const garages = usePlaces('garage')
  const actions = useVehicleActions(vehicleId)
  const [garage, setGarage] = useState('')
  const [primary, setPrimary] = useState(true)
  const [message, setMessage] = useState<string | null>(null)
  // only an approved garage can take a vehicle from here (the API refuses any other)
  const usable = (garages.data ?? []).filter((g) => g.status === 'APPROVED')

  const submit = async () => {
    setMessage(null)
    try {
      await actions.assignGarage.mutateAsync({ garage, primary })
      toast.success(t('assign.garageSaved'))
      onClose()
    } catch (e) {
      setMessage(apiError(e))
    }
  }

  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>{t('assign.garageTitle')}</DialogTitle>
        <DialogDescription className="sr-only">{t('assign.garageTitle')}</DialogDescription>
      </DialogHeader>
      <div className="grid gap-3">
        {usable.length === 0 && !garages.isLoading ? (
          <p className="m-0 text-sm text-muted">{t('assign.none')}</p>
        ) : (
          <Field label={t('assign.garage')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={garage}
                onChange={(e) => setGarage(e.target.value)}
              >
                <option value="">—</option>
                {usable.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.garage_no} ·{' '}
                    {pickLang(g as unknown as Record<string, unknown>, 'name', lang)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        )}
        <label className="flex min-h-11 items-center gap-2">
          <input type="checkbox" checked={primary} onChange={(e) => setPrimary(e.target.checked)} />
          {t('assign.primary')}
        </label>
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
        <Button onClick={() => void submit()} disabled={!garage || actions.assignGarage.isPending}>
          {t('assign.submit')}
        </Button>
      </DialogFooter>
    </DialogContent>
  )
}

export function AssignGarageDialog({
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
