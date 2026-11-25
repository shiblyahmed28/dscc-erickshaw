import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useTranslation } from 'react-i18next'
import { useAuth } from 'react-oidc-context'
import { useSearchParams } from 'react-router'
import { z } from 'zod'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { PageHeader } from '@/shared/components/PageHeader'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { loginExtraParams } from '@/shared/auth/oidcConfig'
import { useLang } from '@/shared/i18n/useLang'
import { Field, FormShell } from '../components/CodeForms'
import { passwordRule } from '../components/passwordRule'

const schema = z.object({ password: passwordRule, confirm: z.string() })

/** The one-time link of an account made at the counter (W2.1): choose the first password. */
export default function SetPasswordPage() {
  const { t } = useTranslation(['auth'])
  const auth = useAuth()
  const lang = useLang()
  const apiError = useApiError()
  const [params] = useSearchParams()
  // keep the token out of the address bar, the history and any Referer header once it is read
  const [token] = useState(() => params.get('token') ?? '')
  useEffect(() => {
    if (token) window.history.replaceState(null, '', window.location.pathname)
  }, [token])
  const [serverError, setServerError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) })
  const submit = handleSubmit(async (values) => {
    if (values.password !== values.confirm) {
      setError('confirm', { message: 'auth:password.mismatch' })
      return
    }
    setServerError(null)
    try {
      const res = await apiFetch<{ login: string }>('/public/citizen/set-password/', {
        method: 'POST',
        body: { token, password: values.password },
      })
      await auth.signinRedirect({
        login_hint: res.login,
        extraQueryParams: loginExtraParams(lang),
      })
    } catch (e) {
      setServerError(apiError(e))
    }
  })
  return (
    <div className="mx-auto grid w-full max-w-lg gap-4">
      <PageHeader title={t('setPassword.title')} subtitle={t('setPassword.intro')} />
      <FormShell onSubmit={() => void submit()}>
        <Field
          id="password"
          label={t('password.new')}
          type="password"
          autoComplete="new-password"
          hint={t('password.policy')}
          error={errors.password?.message}
        >
          {(p) => <Input {...p} {...register('password')} />}
        </Field>
        <Field
          id="confirm"
          label={t('password.confirm')}
          type="password"
          autoComplete="new-password"
          error={errors.confirm?.message}
        >
          {(p) => <Input {...p} {...register('confirm')} />}
        </Field>
        {serverError ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {serverError}
          </p>
        ) : null}
        <div>
          <Button type="submit" size="lg" className="min-h-11" disabled={isSubmitting || !token}>
            {t('setPassword.submit')}
          </Button>
        </div>
      </FormShell>
    </div>
  )
}
