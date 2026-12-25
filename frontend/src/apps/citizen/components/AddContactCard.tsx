import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { useLang } from '@/shared/i18n/useLang'
import { useActAs } from '@/shared/actAs/useActAs'
import { useMe } from '@/shared/auth/useMe'
import { toAsciiDigits } from '@/shared/i18n/format'
import { Field } from './CodeForms'

/** Add the second contact (W2.1): the mobile number to an email account, or the email to a mobile
 * account. A code goes to the new contact and must be typed back. Hidden when both are set. */
export function AddContactCard({
  known,
}: {
  /** The contacts in the person's profile: offered, still confirmed with a code. */
  known?: { email?: string; mobile?: string } | null | undefined
}) {
  const { t } = useTranslation(['auth'])
  const me = useMe()
  const acting = useActAs('citizen')
  const lang = useLang()
  const apiError = useApiError()
  const queryClient = useQueryClient()
  const [typed, setContact] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const [sentTo, setSentTo] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const contacts = me.data?.contacts
  // the contacts are the signed-in account's: a super admin acting as a citizen would add the
  // citizen's number to their own account (X11, I-61)
  if (acting) return null
  if (!contacts || (contacts.email && contacts.mobile)) return null
  const missing = contacts.mobile ? 'email' : 'mobile'
  const contact = typed ?? known?.[missing] ?? ''

  const run = async (fn: () => Promise<void>) => {
    setError(null)
    setBusy(true)
    try {
      await fn()
    } catch (e) {
      setError(apiError(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section
      aria-label={t('addContact.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      data-testid="add-contact"
    >
      <p className="m-0 font-semibold">{t(`addContact.${missing}.title`)}</p>
      <p className="m-0 text-sm text-muted">{t(`addContact.${missing}.help`)}</p>
      {sentTo === null ? (
        <>
          <Field id="new-contact" label={t(`addContact.${missing}.label`)} inputMode="text">
            {(p) => <Input {...p} value={contact} onChange={(e) => setContact(e.target.value)} />}
          </Field>
          <div>
            <Button
              className="min-h-11"
              disabled={busy || !contact.trim()}
              onClick={() =>
                void run(async () => {
                  const res = await apiFetch<{ contact_hint: string }>('/iam/me/contact/code/', {
                    method: 'POST',
                    body: { contact: contact.trim(), lang },
                  })
                  setSentTo(res.contact_hint)
                })
              }
            >
              {t('addContact.send')}
            </Button>
          </div>
        </>
      ) : (
        <>
          <p className="m-0">{t('code.sentTo', { to: sentTo })}</p>
          <Field id="new-contact-code" label={t('code.label')} inputMode="numeric">
            {(p) => (
              <Input
                {...p}
                value={code}
                maxLength={6}
                onChange={(e) => setCode(toAsciiDigits(e.target.value))}
                autoComplete="one-time-code"
              />
            )}
          </Field>
          <div>
            <Button
              className="min-h-11"
              disabled={busy || code.trim().length !== 6}
              onClick={() =>
                void run(async () => {
                  await apiFetch('/iam/me/contact/confirm/', {
                    method: 'POST',
                    body: { contact: contact.trim(), code: code.trim() },
                  })
                  setSentTo(null)
                  setContact(null)
                  setCode('')
                  await queryClient.invalidateQueries({ queryKey: ['iam', 'me'] })
                })
              }
            >
              {t('addContact.confirm')}
            </Button>
          </div>
        </>
      )}
      {error ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {error}
        </p>
      ) : null}
    </section>
  )
}
