import { Menu } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation } from 'react-router'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from '@/shared/components/ui/sheet'
import { cn } from '@/shared/utils/cn'

/** The ☰ button and the slide-in drawer that holds a shell's menu on a narrow screen (X12.3). The
 * sheet is a dialog, so focus is trapped inside and Escape closes it and gives focus back; moving
 * to another page closes it too. `breakpoint` is the width below which the button shows. */
export function ShellDrawer({
  breakpoint,
  side = 'left',
  children,
}: {
  breakpoint: 820 | 900
  side?: 'left' | 'right'
  children: ReactNode
}) {
  const { t } = useTranslation('common')
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  // moving to another page closes the drawer (adjusted while rendering, not in an effect)
  const [seen, setSeen] = useState(pathname)
  if (seen !== pathname) {
    setSeen(pathname)
    setOpen(false)
  }
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <button
          type="button"
          aria-label={t('shell.openMenu')}
          className={cn(
            'hidden size-11 flex-none place-items-center rounded-md border-0 bg-transparent text-inherit',
            breakpoint === 820 ? 'max-[820px]:grid' : 'max-[900px]:grid',
          )}
        >
          <Menu aria-hidden className="size-5" />
        </button>
      </SheetTrigger>
      <SheetContent
        side={side}
        className="w-[300px] max-w-[86vw] overflow-y-auto bg-side p-3 text-side-ink"
      >
        <SheetTitle className="sr-only">{t('shell.menu')}</SheetTitle>
        <SheetDescription className="sr-only">{t('shell.menuHint')}</SheetDescription>
        {children}
      </SheetContent>
    </Sheet>
  )
}
