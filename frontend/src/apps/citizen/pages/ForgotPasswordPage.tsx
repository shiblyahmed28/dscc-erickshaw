import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useAuth } from 'react-oidc-context'
import { Link } from 'react-router'
import { PageHeader } from '@/shared/components/PageHeader'
import { apiFetch } from '@/shared/api/client'
import { loginExtraParams } from '@/shared/auth/oidcConfig'
import { useLang } from '@/shared/i18n/useLang'
import { CodePasswordStep, ContactStep, type CodeChannel } from '../components/CodeForms'

/** Forgot password (W2.1): a code to the mobile number or email, then a new password.
 *  X8.2: the citizen says whether the code should come by SMS or by e-mail. */
export default function ForgotPasswordPage() {
  const { t } = useTranslation(['auth'])
  const auth = useAuth()
  const lang = useLang()
  const [sent, setSent] = useState<{ contact: string; hint: string; channel: CodeChannel }>()
  const [channel, setChannel] = useState<CodeChannel>('SMS')
  return (
    <div className="mx-auto grid w-full max-w-lg gap-4">
      <PageHeader title={t('forgot.title')} subtitle={t('forgot.intro')} />
      {!sent ? (
        <ContactStep
          endpoint="/public/citizen/code/"
          extra={{ purpose: 'RESET' }}
          label={t('register.contact')}
          hint={channel === 'SMS' ? t('channel.contactHintSms') : t('channel.contactHintEmail')}
          submitLabel={t('forgot.submit')}
          channel={channel}
          onChannelChange={setChannel}
          onSent={(contact, hint) => setSent({ contact, hint, channel })}
        />
      ) : (
        <CodePasswordStep
          sentTo={sent.hint}
          submitLabel={t('forgot.finish')}
          onResend={() => setSent(undefined)}
          post={async (code, password) => {
            const res = await apiFetch<{ login: string }>('/public/citizen/password-reset/', {
              method: 'POST',
              body: { contact: sent.contact, channel: sent.channel, code, password },
            })
            await auth.signinRedirect({
              login_hint: res.login,
              extraQueryParams: loginExtraParams(lang),
            })
          }}
        />
      )}
      <p className="m-0 text-sm text-muted">
        <Link to="/">{t('signIn')}</Link>
      </p>
    </div>
  )
}
