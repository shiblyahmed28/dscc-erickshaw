import { type ReactNode, useId, useState } from 'react'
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
  title: string
  description?: string
  /** When true the user must type a reason before confirming (reject / cancel flows). */
  requireReason?: boolean
  confirmLabel?: string
  destructive?: boolean
  /** Extra fields shown above the reason. */
  children?: ReactNode
  /** A dialog that stays open when the server refuses passes its message (null: none yet): it is
   *  shown here and the typed reason is kept. The caller unmounts the dialog on success. */
  error?: string | null
  /** Something in `children` is still missing. */
  confirmDisabled?: boolean
  onConfirm: (reason: string) => void
  onCancel: () => void
}

export function ConfirmDialog({
  open,
  title,
  description,
  requireReason,
  confirmLabel,
  destructive,
  children,
  error,
  confirmDisabled,
  onConfirm,
  onCancel,
}: Props) {
  const { t } = useTranslation('common')
  const [reason, setReason] = useState('')
  const reasonId = useId()
  // a cancelled reason must not wait there for the next record (it goes to the audit log)
  const cancel = () => {
    setReason('')
    onCancel()
  }
  const canConfirm = !confirmDisabled && (!requireReason || reason.trim().length > 0)

  return (
    <Dialog open={open} onOpenChange={(o) => !o && cancel()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription className={description ? undefined : 'sr-only'}>
            {description ?? title}
          </DialogDescription>
        </DialogHeader>
        {children}
        {requireReason ? (
          <div className="grid gap-1.5">
            <Label htmlFor={reasonId}>{t('confirm.reasonLabel')}</Label>
            <textarea
              id={reasonId}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              rows={3}
              required
              className="w-full rounded-md border border-line bg-surface p-2 text-ink"
            />
          </div>
        ) : null}
        {error ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {error}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="outline" onClick={cancel}>
            {t('action.cancel')}
          </Button>
          <Button
            variant={destructive ? 'destructive' : 'default'}
            disabled={!canConfirm}
            onClick={() => {
              onConfirm(reason.trim())
              if (error === undefined) setReason('')
            }}
          >
            {confirmLabel ?? t('action.confirm')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
