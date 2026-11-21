import { useId, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { Label } from '@/shared/components/ui/label'

interface Props {
  open: boolean
  onCancel: () => void
  onConfirm: (body: { reason: string; previous_status: 'LOST' | 'REVOKED' }) => void
}

/** Re-issuing needs a reason; the old card is kept as history marked lost or revoked. */
export function ReissueDialog({ open, onCancel, onConfirm }: Props) {
  const { t } = useTranslation('profiles')
  const { t: tc } = useTranslation('common')
  const [reason, setReason] = useState('')
  const [status, setStatus] = useState<'LOST' | 'REVOKED'>('LOST')
  const reasonId = useId()
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onCancel()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t('card.reissueTitle')}</DialogTitle>
          <DialogDescription>{t('card.reissueHelp')}</DialogDescription>
        </DialogHeader>
        <fieldset className="grid gap-1 border-0 p-0">
          <legend className="mb-1 text-sm font-semibold">{t('card.oldCardWas')}</legend>
          {(['LOST', 'REVOKED'] as const).map((s) => (
            <label key={s} className="flex min-h-11 items-center gap-2">
              <input
                type="radio"
                name="previous_status"
                checked={status === s}
                onChange={() => setStatus(s)}
              />
              {t(`card.status.${s}`)}
            </label>
          ))}
        </fieldset>
        <div className="grid gap-1.5">
          <Label htmlFor={reasonId}>{tc('confirm.reasonLabel')}</Label>
          <textarea
            id={reasonId}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={3}
            className="w-full rounded-md border border-line bg-surface p-2 text-ink"
          />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onCancel}>
            {tc('action.cancel')}
          </Button>
          <Button
            disabled={reason.trim().length === 0}
            onClick={() => {
              onConfirm({ reason: reason.trim(), previous_status: status })
              setReason('')
            }}
          >
            {t('card.reissue')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
