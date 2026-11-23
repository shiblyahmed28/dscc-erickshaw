import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Eye, EyeOff } from 'lucide-react'
import { useAccess } from '@/shared/auth/useAccess'
import { Button } from '@/shared/components/ui/button'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useRevealNid } from '../api/personApi'

interface Props {
  personId: string
  /** `•••••• 4417`, as the API sends it. */
  masked: string
}

/**
 * The NID. A user holding `person.view_full_nid` (police, admin, approver, reviewer by default)
 * sees the full number straight away, no reason prompt (R2.2, ADR-R-004); it can be hidden with one
 * tap. Everyone else sees only the masked form. The API refuses the full number to anyone without
 * the permission, so hiding the button is UX only.
 */
export function MaskedNid({ personId, masked }: Props) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const access = useAccess()
  const reveal = useRevealNid(personId)
  const allowed = access.has('person.view_full_nid') && Boolean(masked)
  const [nid, setNid] = useState<string | null>(null)
  const [hidden, setHidden] = useState(false)
  const asked = useRef<string | null>(null)

  useEffect(() => {
    if (!allowed || asked.current === personId) return
    asked.current = personId
    reveal.mutate('', { onSuccess: (out) => setNid(out.nid) })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [allowed, personId])

  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)
  if (!masked) return <span className="text-muted">{t('nid.missing')}</span>
  const showing = allowed && nid !== null && !hidden

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span dir="ltr" className="font-mono tracking-wider" data-testid="nid-value">
        {digits(showing && nid ? nid : masked)}
      </span>
      {allowed && nid !== null ? (
        <Button variant="ghost" size="sm" onClick={() => setHidden((h) => !h)}>
          {showing ? (
            <>
              <EyeOff aria-hidden className="size-4" /> {t('nid.hide')}
            </>
          ) : (
            <>
              <Eye aria-hidden className="size-4" /> {t('nid.reveal')}
            </>
          )}
        </Button>
      ) : null}
    </span>
  )
}
