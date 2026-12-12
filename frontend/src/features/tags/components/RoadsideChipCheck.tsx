import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Can } from '@/shared/auth/Can'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { useVehicleChipCheck } from '../api/tagsApi'
import { ChipTapPanel } from './ChipTapPanel'

/** "চিপ যাচাই": any officer taps the chassis chip from the vehicle's profile, at any time (X13.2).
 * The check is recorded by the server as a tag event; nothing is kept on the vehicle. */
export function RoadsideChipCheck({ vehicleId }: { vehicleId: string }) {
  const { t } = useTranslation('tags')
  const [open, setOpen] = useState(false)
  const check = useVehicleChipCheck(vehicleId)
  return (
    <Can perm="tags.verify">
      <Button variant="outline" className="print:hidden" onClick={() => setOpen(true)}>
        {t('roadside.button')}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        {open ? (
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t('roadside.title')}</DialogTitle>
              <DialogDescription>{t('roadside.help')}</DialogDescription>
            </DialogHeader>
            <ChipTapPanel run={(url) => check.mutateAsync(url)} />
          </DialogContent>
        ) : null}
      </Dialog>
    </Can>
  )
}
