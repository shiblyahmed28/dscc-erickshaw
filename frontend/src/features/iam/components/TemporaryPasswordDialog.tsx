import { useState } from 'react'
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

interface Props {
  /** The one-time password; the dialog is open while this is set. */
  password: string | null
  onClose: () => void
}

/** Shows a generated password exactly once (it is not stored anywhere). */
export function TemporaryPasswordDialog({ password, onClose }: Props) {
  const { t } = useTranslation('iam')
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    if (!password) return
    try {
      await navigator.clipboard.writeText(password)
      setCopied(true)
    } catch {
      setCopied(false) // clipboard blocked: the password is selectable on screen
    }
  }
  return (
    <Dialog open={password !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t('password.title')}</DialogTitle>
          <DialogDescription>{t('password.body')}</DialogDescription>
        </DialogHeader>
        <p
          data-testid="temporary-password"
          className="m-0 rounded-md border border-line bg-soft p-3 text-center font-mono text-lg select-all"
        >
          {password}
        </p>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => void copy()}>
            {copied ? t('password.copied') : t('password.copy')}
          </Button>
          <Button type="button" onClick={onClose}>
            {t('password.done')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
