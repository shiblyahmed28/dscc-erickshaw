import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useTranslation } from 'react-i18next'
import { useAuth } from 'react-oidc-context'
import { z } from 'zod'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { PageHeader } from '@/shared/components/PageHeader'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { loginExtraParams } from '@/shared/auth/oidcConfig'
import { useLang } from '@/shared/i18n/useLang'

// Messages are i18n keys (validation namespace), translated when rendered.
const schema = z.object({
  email: z.string().trim().min(1, 'validation:required').email('validation:email'),
  full_name_bn: z.string().trim().min(1, 'validation:required').max(150, 'validation:invalid'),
  full_name_en: z.string().trim().max(150, 'validation:invalid').optional(),
})
type FormValues = z.infer<typeof schema>

export default function RegisterPage() {
  const { t } = useTranslation(['auth', 'validation'])
  const auth = useAuth()
  const lang = useLang()
  const apiError = useApiError()
  const [serverError, setServerError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) })

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null)
    try {
      const res = await apiFetch<{ login_hint: string }>('/public/citizen-signup/', {
        method: 'POST',
        body: { ...values, full_name_en: values.full_name_en ?? '' },
      })
      // Account exists (or already existed: the answer is identical): continue to the emailed code.
      await auth.signinRedirect({
        login_hint: res.login_hint,
        extraQueryParams: loginExtraParams(lang),
      })
    } catch (e) {
      setServerError(apiError(e))
    }
  })

  const field = (
    id: keyof FormValues,
    label: string,
    opts: { type?: string; autoComplete?: string; optional?: boolean } = {},
  ) => {
    const err = errors[id]?.message
    return (
      <div className="grid gap-1.5">
        <Label htmlFor={id}>
          {label}
          {opts.optional ? (
            <span className="ml-1 text-muted">({t('register.optional')})</span>
          ) : null}
        </Label>
        <Input
          id={id}
          type={opts.type ?? 'text'}
          autoComplete={opts.autoComplete}
          aria-invalid={err ? true : undefined}
          aria-describedby={err ? `${id}-error` : undefined}
          className="min-h-11"
          {...register(id)}
        />
        {err ? (
          <p id={`${id}-error`} role="alert" className="m-0 text-sm text-bad">
            {t(err)}
          </p>
        ) : null}
      </div>
    )
  }

  return (
    <div className="mx-auto grid w-full max-w-lg gap-4">
      <PageHeader title={t('register.title')} subtitle={t('register.intro')} />
      <form
        onSubmit={(e) => void onSubmit(e)}
        noValidate
        className="grid gap-4 rounded-xl border border-line bg-surface p-5"
      >
        {field('email', t('register.email'), { type: 'email', autoComplete: 'email' })}
        {field('full_name_bn', t('register.nameBn'), { autoComplete: 'name' })}
        {field('full_name_en', t('register.nameEn'), { optional: true })}
        {serverError ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {t('register.failed')} {serverError}
          </p>
        ) : null}
        <div>
          <Button type="submit" size="lg" className="min-h-11" disabled={isSubmitting}>
            {isSubmitting ? t('register.submitting') : t('register.submit')}
          </Button>
        </div>
      </form>
    </div>
  )
}
