import { useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useTranslation } from 'react-i18next'
import { z } from 'zod'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { useLang } from '@/shared/i18n/useLang'
import { passwordRule } from './passwordRule'
import { toAsciiDigits } from '@/shared/i18n/format'

export interface FieldProps {
  id: string
  label: string
  type?: string
  autoComplete?: string
  inputMode?: 'numeric' | 'tel' | 'email' | 'text'
  hint?: string
  error?: string | undefined
}

export function Field({
  id,
  label,
  type = 'text',
  autoComplete,
  inputMode,
  hint,
  error,
  children,
}: FieldProps & { children: (props: Record<string, unknown>) => ReactNode }) {
  const { t } = useTranslation(['auth'])
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children({
        id,
        type,
        autoComplete,
        inputMode,
        'aria-invalid': error ? true : undefined,
        'aria-describedby': error ? `${id}-error` : hint ? `${id}-hint` : undefined,
        className: 'min-h-11',
      })}
      {hint && !error ? (
        <p id={`${id}-hint`} className="m-0 text-sm text-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} role="alert" className="m-0 text-sm text-bad">
          {t(error)}
        </p>
      ) : null}
    </div>
  )
}

export function FormShell({ onSubmit, children }: { onSubmit: () => void; children: ReactNode }) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        onSubmit()
      }}
      noValidate
      className="grid gap-4 rounded-xl border border-line bg-surface p-5"
    >
      {children}
    </form>
  )
}

const contactSchema = z.object({
  contact: z.string().trim().min(1, 'validation:required').max(254, 'validation:invalid'),
})

/** How the citizen wants the code to arrive: by SMS or by e-mail (X8.2). */
export type CodeChannel = 'SMS' | 'EMAIL'

/**
 * The channel choice (X8.2): the citizen says how the code should reach them. The choice is
 * sent with the request, so a mobile number typed by mistake is not silently sent by e-mail
 * (and an e-mail is not sent by text).
 */
export function ChannelChoice({
  value,
  onChange,
}: {
  value: CodeChannel
  onChange: (channel: CodeChannel) => void
}) {
  const { t } = useTranslation(['auth'])
  return (
    <fieldset className="grid gap-2 rounded-lg border border-line p-3">
      <legend className="px-1 font-semibold">{t('channel.label')}</legend>
      <label className="flex items-start gap-2">
        <input
          type="radio"
          name="code-channel"
          value="SMS"
          checked={value === 'SMS'}
          onChange={() => onChange('SMS')}
        />
        <span>
          {t('channel.sms')}
          <span className="block text-[12.5px] text-muted">{t('channel.smsHint')}</span>
        </span>
      </label>
      <label className="flex items-start gap-2">
        <input
          type="radio"
          name="code-channel"
          value="EMAIL"
          checked={value === 'EMAIL'}
          onChange={() => onChange('EMAIL')}
        />
        <span>
          {t('channel.email')}
          <span className="block text-[12.5px] text-muted">{t('channel.emailHint')}</span>
        </span>
      </label>
    </fieldset>
  )
}

/** Step 1 of sign-up, reset and add-contact: ask for the contact, send the code. */
export function ContactStep({
  endpoint,
  extra,
  submitLabel,
  label,
  hint,
  onSent,
  validate,
  channel,
  onChannelChange,
  children,
}: {
  endpoint: string
  extra?: Record<string, unknown>
  submitLabel: string
  label: string
  hint: string
  onSent: (contact: string, hint: string, values: Record<string, string>) => void
  /** Checked before anything is sent (extra fields of the form). */
  validate?: () => boolean
  /** X8.2: the channel the citizen chose (the code goes this way). */
  channel?: CodeChannel
  onChannelChange?: (channel: CodeChannel) => void
  children?: ReactNode
}) {
  const { t } = useTranslation(['auth', 'validation'])
  const lang = useLang()
  const apiError = useApiError()
  const [serverError, setServerError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<{ contact: string; [k: string]: string }>({
    resolver: zodResolver(contactSchema.passthrough()) as never,
  })
  const submit = handleSubmit(async (values) => {
    setServerError(null)
    if (validate && !validate()) return
    // a good address with the other channel ticked is not a wrong address (B-140)
    const isEmail = values.contact.includes('@')
    if (channel && isEmail !== (channel === 'EMAIL')) {
      setError('contact', { message: isEmail ? 'auth:channel.isEmail' : 'auth:channel.isMobile' })
      return
    }
    try {
      const res = await apiFetch<{ contact_hint: string }>(endpoint, {
        method: 'POST',
        body: {
          ...extra,
          contact: values.contact.trim(),
          lang,
          ...(channel ? { channel } : {}),
        },
      })
      onSent(values.contact.trim(), res.contact_hint, values)
    } catch (e) {
      setServerError(apiError(e))
    }
  })
  // an empty form shows every missing field at once, not the contact first and then the rest
  const send = () => {
    validate?.()
    void submit()
  }
  return (
    <FormShell onSubmit={send}>
      {channel && onChannelChange ? (
        <ChannelChoice value={channel} onChange={onChannelChange} />
      ) : null}
      <Field
        id="contact"
        label={label}
        autoComplete="username"
        inputMode={channel === 'SMS' ? 'tel' : channel === 'EMAIL' ? 'email' : 'text'}
        hint={hint}
        error={errors.contact?.message}
      >
        {(p) => <Input {...p} {...register('contact')} />}
      </Field>
      {children}
      {serverError ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {serverError}
        </p>
      ) : null}
      <div>
        <Button type="submit" size="lg" className="min-h-11" disabled={isSubmitting}>
          {isSubmitting ? t('register.submitting') : submitLabel}
        </Button>
      </div>
    </FormShell>
  )
}

const codeSchema = z.object({
  // a code typed in Bangla digits is the same code (B-027)
  code: z
    .string()
    .trim()
    .transform(toAsciiDigits)
    .pipe(z.string().regex(/^\d{6}$/, 'auth:code.invalid')),
  password: passwordRule,
  confirm: z.string(),
})

/** Step 2: the code and a new password (sign-up, reset). `post` receives code and password. */
export function CodePasswordStep({
  sentTo,
  submitLabel,
  post,
  onResend,
}: {
  sentTo: string
  submitLabel: string
  post: (code: string, password: string) => Promise<void>
  onResend: () => void
}) {
  const { t } = useTranslation(['auth', 'validation'])
  const apiError = useApiError()
  const [serverError, setServerError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof codeSchema>>({ resolver: zodResolver(codeSchema) })
  const submit = handleSubmit(async (values) => {
    if (values.password !== values.confirm) {
      setError('confirm', { message: 'auth:password.mismatch' })
      return
    }
    setServerError(null)
    try {
      await post(values.code, values.password)
    } catch (e) {
      setServerError(apiError(e))
    }
  })
  return (
    <FormShell onSubmit={() => void submit()}>
      <p className="m-0">{t('code.sentTo', { to: sentTo })}</p>
      <Field
        id="code"
        label={t('code.label')}
        autoComplete="one-time-code"
        inputMode="numeric"
        error={errors.code?.message}
      >
        {(p) => <Input {...p} {...register('code')} maxLength={6} />}
      </Field>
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
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" size="lg" className="min-h-11" disabled={isSubmitting}>
          {isSubmitting ? t('register.submitting') : submitLabel}
        </Button>
        <Button type="button" variant="ghost" className="min-h-11" onClick={onResend}>
          {t('code.resend')}
        </Button>
      </div>
    </FormShell>
  )
}
