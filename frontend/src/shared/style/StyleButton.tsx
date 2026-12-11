import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Palette } from 'lucide-react'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { useUiStyle } from './context'
import { UiStyleSwitch } from './UiStyleSwitch'

/** The officer's user menu: an icon that opens the choice of style. */
export function StyleButton() {
  const { t } = useTranslation('common')
  const { appearance } = useUiStyle()
  const [open, setOpen] = useState(false)
  if (!appearance.user_switch || appearance.enabled.length < 2) return null
  return (
    <>
      <Button
        variant="ghost"
        size="icon-sm"
        className="text-inherit hover:text-inherit"
        aria-label={t('style.label')}
        title={t('style.label')}
        onClick={() => setOpen(true)}
      >
        <Palette aria-hidden />
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="text-ink">
          <DialogHeader>
            <DialogTitle>{t('style.label')}</DialogTitle>
            <DialogDescription>{t('style.hint')}</DialogDescription>
          </DialogHeader>
          <UiStyleSwitch />
        </DialogContent>
      </Dialog>
    </>
  )
}
