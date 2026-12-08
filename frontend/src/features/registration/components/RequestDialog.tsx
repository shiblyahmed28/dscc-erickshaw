import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { NidInput } from '@/shared/components/NidInput'
import { Button } from '@/shared/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/shared/components/ui/dialog'
import { FileUpload } from '@/shared/files/FileUpload'
import { apiFetch } from '@/shared/api/client'

export type RequestKind = 'TRANSFER' | 'DUPLICATE_PLATE' | 'DUPLICATE_BLUE_BOOK' | 'CANCEL'

interface Props {
  kind: RequestKind
  /** Where the request is posted (officer or citizen endpoint). */
  endpoint: string
  /** The citizen names the buyer by NID and uploads through the citizen file endpoint. */
  citizen?: boolean
  onClose: () => void
  onDone?: (applicationNo: string) => void
}

/** The short form of a transfer, duplicate or cancellation request (one dialog for the four types). */
export function RequestDialog({ kind, endpoint, citizen = false, onClose, onDone }: Props) {
  const { t } = useTranslation('registration')
  const apiError = useApiError()
  const [reason, setReason] = useState(kind === 'CANCEL' ? '' : 'LOST')
  const [gd, setGd] = useState('')
  const [nid, setNid] = useState('')
  const [personId, setPersonId] = useState('')
  const [consent, setConsent] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const duplicate = kind === 'DUPLICATE_PLATE' || kind === 'DUPLICATE_BLUE_BOOK'
  const ready =
    kind === 'TRANSFER'
      ? Boolean(consent) && (Boolean(nid.replace(/\D/g, '')) || Boolean(personId.trim()))
      : kind === 'CANCEL'
        ? reason.trim().length > 0
        : reason !== 'LOST' || gd.trim().length > 0

  const submit = () => {
    setBusy(true)
    setError(null)
    const body: Record<string, string> = { type: kind }
    if (kind === 'TRANSFER') {
      body.consent_file_id = consent
      if (nid) body.new_owner_nid = nid.replace(/\D/g, '')
      if (personId.trim() && !citizen) body.new_owner_id = personId.trim()
    } else {
      body.reason = reason
      if (duplicate && gd.trim()) body.gd_number = gd.trim()
    }
    apiFetch<{ application_no: string }>(endpoint, { method: 'POST', body })
      .then((r) => {
        toast.success(t('request.done', { no: r.application_no }))
        onDone?.(r.application_no)
        onClose()
      })
      .catch((e: unknown) => setError(apiError(e)))
      .finally(() => setBusy(false))
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t(`request.title.${kind}`)}</DialogTitle>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (ready) submit()
          }}
        >
          <p className="m-0 text-sm text-muted">{t(`request.help.${kind}`)}</p>
          {kind === 'TRANSFER' ? (
            <>
              <NidInput label={t('request.newOwnerNid')} value={nid} onValueChange={setNid} />
              {citizen ? null : (
                <TextField
                  label={t('request.newOwnerId')}
                  value={personId}
                  onChange={(e) => setPersonId(e.target.value)}
                  dir="ltr"
                />
              )}
              <div className="grid gap-1">
                <span className="text-sm">{t('request.consent')}</span>
                <FileUpload
                  purpose="APPLICATION_DOC"
                  {...(citizen ? { endpoint: '/citizen/files/' } : {})}
                  onUploaded={(f) => setConsent(f.id)}
                />
                {consent ? (
                  <span className="text-xs text-muted">✓ {t('request.attached')}</span>
                ) : null}
              </div>
            </>
          ) : kind === 'CANCEL' ? (
            <TextField
              label={t('request.reason')}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          ) : (
            <>
              <Field label={t('request.reason')}>
                {(id) => (
                  <select
                    id={id}
                    className={selectClass}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                  >
                    <option value="LOST">{t('request.lost')}</option>
                    <option value="DAMAGED">{t('request.damaged')}</option>
                  </select>
                )}
              </Field>
              <TextField
                label={t('request.gd')}
                value={gd}
                required={reason === 'LOST'}
                onChange={(e) => setGd(e.target.value)}
                dir="ltr"
              />
            </>
          )}
          {error ? (
            <p role="alert" className="m-0 text-sm text-bad">
              {error}
            </p>
          ) : null}
          <div className="flex gap-2">
            <Button type="submit" className="min-h-11" disabled={!ready || busy}>
              {t('request.send')}
            </Button>
            <Button type="button" variant="outline" className="min-h-11" onClick={onClose}>
              {t('request.cancel')}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}
