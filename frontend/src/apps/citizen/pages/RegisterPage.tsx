import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useAuth } from 'react-oidc-context'
import { Link } from 'react-router'
import { Input } from '@/shared/components/ui/input'
import { PageHeader } from '@/shared/components/PageHeader'
import { apiFetch } from '@/shared/api/client'
import { loginExtraParams } from '@/shared/auth/oidcConfig'
import { useLang } from '@/shared/i18n/useLang'
import { CodePasswordStep, ContactStep, Field, type CodeChannel } from '../components/CodeForms'

/** Sign-up (W2.1): a mobile number or an email, the code sent to it, then name and password.
 *  X8.2: the citizen says whether the code should come by SMS or by e-mail. */
export default function RegisterPage() {
  const { t } = useTranslation(['auth', 'validation'])
  const auth = useAuth()
  const lang = useLang()
  const [sent, setSent] = useState<{
    contact: string
    hint: string
    nameBn: string
    nameEn: string
    channel: CodeChannel
  }>()
  const [step, setStep] = useState<1 | 2>(1)
  const [nameBn, setNameBn] = useState('')
  const [nameEn, setNameEn] = useState('')
  const [nameError, setNameError] = useState<string>()
  const [channel, setChannel] = useState<CodeChannel>('SMS')

  return (
    <div className="mx-auto grid w-full max-w-lg gap-4">
      <PageHeader title={t('register.title')} subtitle={t('register.intro')} />
      {step === 1 || !sent ? (
        <ContactStep
          endpoint="/public/citizen/code/"
          extra={{ purpose: 'SIGNUP' }}
          label={t('register.contact')}
          hint={channel === 'SMS' ? t('channel.contactHintSms') : t('channel.contactHintEmail')}
          submitLabel={t('register.submit')}
          channel={channel}
          onChannelChange={setChannel}
          validate={() => {
            if (!nameBn.trim()) {
              setNameError('validation:required')
              return false
            }
            setNameError(undefined)
            return true
          }}
          onSent={(contact, hint) => {
            setSent({
              contact,
              hint,
              nameBn: nameBn.trim(),
              nameEn: nameEn.trim(),
              channel,
            })
            setStep(2)
          }}
        >
          <Field
            id="full_name_bn"
            label={t('register.nameBn')}
            error={nameError}
            autoComplete="name"
          >
            {(p) => <Input {...p} value={nameBn} onChange={(e) => setNameBn(e.target.value)} />}
          </Field>
          <Field id="full_name_en" label={`${t('register.nameEn')} (${t('register.optional')})`}>
            {(p) => <Input {...p} value={nameEn} onChange={(e) => setNameEn(e.target.value)} />}
          </Field>
        </ContactStep>
      ) : (
        <CodePasswordStep
          sentTo={sent.hint}
          submitLabel={t('register.finish')}
          onResend={() => setStep(1)}
          post={async (code, password) => {
            const res = await apiFetch<{ login: string }>('/public/citizen/signup/', {
              method: 'POST',
              body: {
                contact: sent.contact,
                channel: sent.channel,
                code,
                password,
                full_name_bn: sent.nameBn,
                full_name_en: sent.nameEn,
              },
            })
            await auth.signinRedirect({
              login_hint: res.login,
              extraQueryParams: loginExtraParams(lang),
            })
          }}
        />
      )}
      <p className="m-0 text-sm text-muted">
        {t('register.haveAccount')} <Link to="/">{t('signIn')}</Link>
      </p>
    </div>
  )
}
