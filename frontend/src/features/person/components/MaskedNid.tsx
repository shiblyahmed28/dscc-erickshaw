import { useEffect, useId, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Eye, EyeOff } from 'lucide-react'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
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
import { formatNumber, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRevealNid } from '../api/personApi'

/** Seconds the full NID stays on screen (the server says the same in `expires_in`). */
export const REVEAL_SECONDS = 30
const MIN_REASON = 10

interface Props {
  personId: string
  /** `•••••• 4417`, as the API sends it. */
  masked: string
}

/**
 * The NID, masked. Only a user holding `person.view_full_nid` sees the button; it asks for a reason
 * (audited on the server), shows the full number for 30 seconds, then masks it again. Hiding the
 * button is UX only: the API refuses everyone else (403).
 */
export function MaskedNid({ personId, masked }: Props) {
  const { t } = useTranslation('person')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const reveal = useRevealNid(personId)
  const reasonId = useId()
  const [asking, setAsking] = useState(false)
  const [reason, setReason] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const [shown, setShown] = useState<{ nid: string; until: number } | null>(null)
  const [now, setNow] = useState(0)

  useEffect(() => {
    if (!shown) return
    const timer = setInterval(() => {
      const t0 = Date.now()
      setNow(t0)
      if (t0 >= shown.until) setShown(null)
    }, 1000)
    return () => clearInterval(timer)
  }, [shown])

  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)
  const seconds = shown ? Math.max(0, Math.ceil((shown.until - now) / 1000)) : 0

  const submit = async () => {
    if (reason.trim().length < MIN_REASON) {
      setProblem(t('nid.revealReasonShort'))
      return
    }
    setProblem(null)
    try {
      const out = await reveal.mutateAsync(reason.trim())
      setNow(Date.now())
      setShown({ nid: out.nid, until: Date.now() + out.expires_in * 1000 })
      setAsking(false)
      setReason('')
    } catch (e) {
      setProblem(apiError(e))
    }
  }

  if (!masked) return <span className="text-muted">{t('nid.missing')}</span>

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span dir="ltr" className="font-mono tracking-wider" data-testid="nid-value">
        {digits(shown ? shown.nid : masked)}
      </span>
      {shown ? (
        <>
          <span role="status" className="text-xs text-muted">
            {t('nid.shownFor', { seconds: formatNumber(seconds, lang) })}
          </span>
          <Button variant="ghost" size="sm" onClick={() => setShown(null)}>
            <EyeOff aria-hidden className="size-4" /> {t('nid.hide')}
          </Button>
        </>
      ) : access.has('person.view_full_nid') ? (
        <Button variant="ghost" size="sm" onClick={() => setAsking(true)}>
          <Eye aria-hidden className="size-4" /> {t('nid.reveal')}
        </Button>
      ) : null}
      <Dialog open={asking} onOpenChange={(o) => !o && setAsking(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('nid.revealTitle')}</DialogTitle>
            <DialogDescription>
              {t('nid.revealDescription', { seconds: formatNumber(REVEAL_SECONDS, lang) })}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-1.5">
            <Label htmlFor={reasonId}>{t('nid.revealReason')}</Label>
            <textarea
              id={reasonId}
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full rounded-md border border-line bg-surface p-2 text-ink"
            />
            {problem ? (
              <p role="alert" className="m-0 text-[12.5px] text-bad">
                {problem}
              </p>
            ) : null}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAsking(false)}>
              {tc('action.cancel')}
            </Button>
            <Button onClick={() => void submit()} disabled={reveal.isPending}>
              {t('nid.revealConfirm')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </span>
  )
}
