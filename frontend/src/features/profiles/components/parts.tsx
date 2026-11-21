import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { displayName, useMe } from '@/shared/auth/useMe'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

export function Section({
  title,
  actions,
  children,
}: {
  title: string
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <section
      aria-label={title}
      className="grid content-start gap-2 rounded-xl border border-line bg-surface p-4 break-inside-avoid"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="m-0 text-sm font-semibold">{title}</h3>
        {actions ? <div className="flex gap-2 print:hidden">{actions}</div> : null}
      </div>
      {children}
    </section>
  )
}

export function Field({ label, value }: { label: string; value: ReactNode | null | undefined }) {
  const empty = value === null || value === undefined || value === ''
  return (
    <div className="grid gap-0.5">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="m-0">{empty ? '—' : value}</dd>
    </div>
  )
}

/** A part that a later phase fills in: shows "—" and says which phase brings it. */
export function Later({ title, phase }: { title: string; phase: string }) {
  const { t } = useTranslation('profiles')
  return (
    <Section title={title}>
      <p className="m-0 text-sm text-muted">
        <span aria-hidden>— </span>
        {t('later', { phase })}
      </p>
    </Section>
  )
}

/** Shown only when printing: who printed it and when (the sidebar and top bar are hidden). */
export function PrintStamp() {
  const { t } = useTranslation('profiles')
  const lang = useLang()
  const me = useMe()
  return (
    <p className="m-0 hidden text-xs text-muted print:block">
      {t('print.stamp', {
        date: formatDateTime(new Date(), lang),
        user: displayName(me.data, lang),
      })}
    </p>
  )
}
