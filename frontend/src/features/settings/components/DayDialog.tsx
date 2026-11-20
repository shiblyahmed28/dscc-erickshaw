import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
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
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { useCalendarActions } from '../api/settingsApi'
import type { CalendarException } from '../types'

interface Props {
  day: string | null
  exception: CalendarException | undefined
  defaultWorking: boolean
  today: string
  isSuperAdmin: boolean
  canWrite: boolean
  onClose: () => void
}

/** Set one date as a holiday or a special working day (or back to the normal week rule). */
function DayDialogInner({
  day,
  exception,
  defaultWorking,
  today,
  isSuperAdmin,
  canWrite,
  onClose,
}: Props) {
  const { t } = useTranslation('settings')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const actions = useCalendarActions()
  const [working, setWorking] = useState(exception ? exception.is_working_day : defaultWorking)
  const [noteBn, setNoteBn] = useState(exception?.note_bn ?? '')
  const [noteEn, setNoteEn] = useState(exception?.note_en ?? '')
  const [reason, setReason] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const past = day !== null && day < today
  const locked = past && !isSuperAdmin
  const readOnly = locked || !canWrite

  const run = async (action: () => Promise<unknown>, done: string) => {
    setMessage(null)
    try {
      await action()
      toast.success(t(done))
      onClose()
    } catch (e) {
      setMessage(apiError(e))
    }
  }

  return (
    <Dialog open={day !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{day ? formatDate(day, lang) : ''}</DialogTitle>
          <DialogDescription>
            {t('calendar.day.default', {
              state: t(defaultWorking ? 'calendar.day.working' : 'calendar.day.off'),
            })}
          </DialogDescription>
        </DialogHeader>
        {past ? (
          <p role="note" className="m-0 text-sm text-muted">
            {t(locked ? 'calendar.day.locked' : 'calendar.day.superLocked')}
          </p>
        ) : null}
        <label className="flex min-h-11 items-center gap-2">
          <input
            type="checkbox"
            checked={working}
            disabled={readOnly}
            onChange={(e) => setWorking(e.target.checked)}
          />
          {t('calendar.day.isWorking')}
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t('calendar.day.noteBn')}
            value={noteBn}
            disabled={readOnly}
            onChange={(e) => setNoteBn(e.target.value)}
          />
          <TextField
            label={t('calendar.day.noteEn')}
            value={noteEn}
            disabled={readOnly}
            onChange={(e) => setNoteEn(e.target.value)}
          />
        </div>
        <TextField
          label={t('calendar.day.reason')}
          value={reason}
          disabled={readOnly}
          onChange={(e) => setReason(e.target.value)}
        />
        {message ? (
          <p role="alert" className="m-0 text-bad">
            {message}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            {tc('action.cancel')}
          </Button>
          {!readOnly && exception && day ? (
            <Button
              variant="outline"
              disabled={!reason.trim()}
              onClick={() =>
                void run(() => actions.clearDay(day, reason.trim()), 'calendar.day.cleared')
              }
            >
              {t('calendar.day.clear')}
            </Button>
          ) : null}
          {!readOnly && day ? (
            <Button
              disabled={!reason.trim()}
              onClick={() =>
                void run(
                  () =>
                    actions.setDay(day, {
                      is_working_day: working,
                      note_bn: noteBn,
                      note_en: noteEn,
                      reason: reason.trim(),
                    }),
                  'calendar.day.saved',
                )
              }
            >
              {t('calendar.day.save')}
            </Button>
          ) : null}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** Remounts for every picked date, so the form always starts from that date's state. */
export function DayDialog(props: Props) {
  return <DayDialogInner key={`${props.day}:${props.exception?.is_working_day}`} {...props} />
}
