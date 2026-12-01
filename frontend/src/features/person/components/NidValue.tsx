import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Check, Copy } from 'lucide-react'
import { Button } from '@/shared/components/ui/button'
import { toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/**
 * The NID in full (Revision X, ADR-X01: no masking for staff), with a copy button. Bangla digits
 * on screen in Bangla; the copied text is always ASCII digits, as other systems expect.
 */
export function NidValue({ nid }: { nid: string }) {
  const { t } = useTranslation('person')
  const lang = useLang()
  const [copied, setCopied] = useState(false)
  if (!nid) return <span className="text-muted">{t('nid.missing')}</span>
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(nid)
      setCopied(true)
    } catch {
      setCopied(false) // clipboard blocked: the number is selectable on screen
    }
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span dir="ltr" className="font-mono tracking-wider" data-testid="nid-value">
        {lang === 'bn' ? toBnDigits(nid) : nid}
      </span>
      <Button variant="ghost" size="sm" onClick={() => void copy()} aria-label={t('nid.copy')}>
        {copied ? (
          <Check aria-hidden className="size-4" />
        ) : (
          <Copy aria-hidden className="size-4" />
        )}
        {copied ? t('nid.copied') : t('nid.copy')}
      </Button>
    </span>
  )
}
