import { useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { EmptyState } from '@/shared/components/EmptyState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Pager } from '@/shared/components/Pager'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  EMPTY_LOG,
  useLog,
  useMeta,
  usePreview,
  useResend,
  useRules,
  useSaveRule,
  useSaveTemplate,
  useTemplates,
  type LogFilters,
} from '../api/notifyApi'
import { useNotifyNames } from '../hooks/useNotifyNames'
import type { Channel, EventRule, Meta, NotifyTemplate } from '../types'

const CHANNELS: Channel[] = ['EMAIL', 'IN_APP', 'SMS', 'PUSH']
type Lang = 'bn' | 'en'

function TemplatesTab({ meta }: { meta: Meta }) {
  const { t } = useTranslation('notify')
  const lang = useLang()
  const apiError = useApiError()
  const templates = useTemplates()
  const names = useNotifyNames()
  const save = useSaveTemplate()
  const preview = usePreview()
  const [event, setEvent] = useState(meta.events[0]?.code ?? '')
  const [channel, setChannel] = useState<Channel>('EMAIL')
  const [tab, setTab] = useState<Lang>('bn')
  const existing = templates.data?.find((x) => x.event_code === event && x.channel === channel)
  const blank = { subject_bn: '', subject_en: '', body_bn: '', body_en: '', is_active: true }
  const [draft, setDraft] = useState<Partial<NotifyTemplate>>(blank)
  const key = `${event}/${channel}/${existing?.id ?? 'new'}/${existing?.updated_at ?? ''}`
  const loaded = useRef('')
  useEffect(() => {
    if (loaded.current === key || templates.isLoading) return
    loaded.current = key
    setDraft(existing ? { ...existing } : blank)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, templates.isLoading])

  const subject = String(draft[`subject_${tab}` as const] ?? '')
  const body = String(draft[`body_${tab}` as const] ?? '')
  const { mutate: runPreview } = preview
  useEffect(() => {
    const id = setTimeout(
      () => runPreview({ event_code: event, channel, lang: tab, subject, body }),
      400,
    )
    return () => clearTimeout(id)
  }, [event, channel, tab, subject, body, runPreview])

  const vars = meta.events.find((e) => e.code === event)?.variables ?? []
  const set = (field: string, value: string | boolean) =>
    setDraft((d) => ({ ...d, [field]: value }))
  const result = preview.data
  const n = (v: number) => formatNumber(v, lang)

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="grid content-start gap-3">
        <div className="flex flex-wrap items-end gap-2">
          <Field label={t('templates.event')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={event}
                onChange={(e) => setEvent(e.target.value)}
              >
                {meta.events.map((e) => (
                  <option key={e.code} value={e.code}>
                    {names.event(e.code)} ({e.code})
                  </option>
                ))}
              </select>
            )}
          </Field>
          <div role="group" aria-label={t('templates.channel')} className="flex gap-1">
            {CHANNELS.map((c) => (
              <Button
                key={c}
                type="button"
                variant={channel === c ? 'default' : 'outline'}
                aria-pressed={channel === c}
                className="min-h-11"
                onClick={() => setChannel(c)}
              >
                {t(`channel.${c}`)}
                {templates.data?.some((x) => x.event_code === event && x.channel === c) ? ' ✓' : ''}
              </Button>
            ))}
          </div>
        </div>
        <div role="tablist" aria-label={t('templates.language')} className="flex gap-2">
          {(['bn', 'en'] as const).map((l) => (
            <button
              key={l}
              role="tab"
              aria-selected={tab === l}
              onClick={() => setTab(l)}
              className={`min-h-11 rounded-full border px-4 text-sm ${tab === l ? 'border-brand bg-brand text-white' : 'border-line bg-surface'}`}
            >
              {l === 'bn' ? 'বাংলা' : 'English'}
            </button>
          ))}
        </div>
        {channel === 'SMS' ? null : (
          <TextField
            label={t('templates.subject')}
            value={subject}
            onChange={(e) => set(`subject_${tab}`, e.target.value)}
            hint={t('templates.chars', { n: n(subject.length), max: n(120) })}
          />
        )}
        <Field
          label={t('templates.body')}
          hint={t('templates.chars', { n: n(body.length), max: channel === 'SMS' ? n(160) : '—' })}
        >
          {(id) => (
            <textarea
              id={id}
              rows={8}
              value={body}
              onChange={(e) => set(`body_${tab}`, e.target.value)}
              className="w-full rounded-md border border-line bg-surface p-2 font-mono text-sm text-ink"
            />
          )}
        </Field>
        <div className="flex flex-wrap items-center gap-1">
          <span className="text-xs text-muted">{t('templates.variables')}:</span>
          {vars.map((v) => (
            <button
              key={v.name}
              type="button"
              title={lang === 'bn' ? v.bn : v.en}
              className="rounded-full border border-line px-2 py-0.5 font-mono text-xs hover:bg-soft"
              onClick={() => set(`body_${tab}`, `${body}{{ ${v.name} }}`)}
            >
              {v.name}
            </button>
          ))}
        </div>
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={draft.is_active ?? true}
            onChange={(e) => set('is_active', e.target.checked)}
          />
          {t('templates.active')}
        </label>
        <Button
          className="min-h-11 justify-self-start"
          disabled={save.isPending}
          onClick={() =>
            save
              .mutateAsync({ ...draft, id: existing?.id, event_code: event, channel })
              .then(() => toast.success(t('templates.saved')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }
        >
          {t('templates.save')}
        </Button>
      </div>
      <section
        aria-label={t('templates.preview')}
        className="grid content-start gap-2 rounded-xl border border-line bg-surface p-4"
      >
        <h3 className="m-0 text-sm font-semibold">{t('templates.preview')}</h3>
        {result?.ok === false ? (
          <ul role="alert" className="m-0 list-disc ps-5 text-sm text-bad">
            {result.problems?.map((p) => (
              <li key={`${p.field}-${p.code}`}>
                {t(`problem.${p.code}`, p.code)}: {p.detail}
              </li>
            ))}
          </ul>
        ) : result ? (
          <>
            {channel === 'SMS' ? null : <p className="m-0 font-semibold">{result.subject}</p>}
            <p className="m-0 whitespace-pre-wrap text-sm" data-testid="preview-body">
              {result.body}
            </p>
            <p className="m-0 text-xs text-muted">
              {t('templates.chars', {
                n: n(result.length ?? 0),
                max: channel === 'SMS' ? n(160) : '—',
              })}
            </p>
            {result.sms_too_long ? (
              <p role="status" className="m-0 text-xs text-warn">
                {t('templates.smsLong')}
              </p>
            ) : null}
          </>
        ) : null}
      </section>
    </div>
  )
}

function RulesTab({ meta }: { meta: Meta }) {
  const { t } = useTranslation('notify')
  const apiError = useApiError()
  const rules = useRules()
  const names = useNotifyNames()
  const save = useSaveRule()
  const [event, setEvent] = useState(meta.events[0]?.code ?? '')
  const [audience, setAudience] = useState('APPLICANT')
  const [custom, setCustom] = useState('')
  const forEvent = useMemo(
    () => (rules.data ?? []).filter((r) => r.event_code === event),
    [rules.data, event],
  )
  const update = (r: EventRule, patch: Partial<EventRule>) =>
    save.mutateAsync({ id: r.id, ...patch }).catch((e: unknown) => toast.error(apiError(e)))
  const toggle = (r: EventRule, c: Channel) =>
    update(r, {
      channels: r.channels.includes(c) ? r.channels.filter((x) => x !== c) : [...r.channels, c],
    })
  return (
    <div className="grid gap-4">
      <Field label={t('templates.event')}>
        {(id) => (
          <select
            id={id}
            className={selectClass}
            value={event}
            onChange={(e) => setEvent(e.target.value)}
          >
            {meta.events.map((e) => (
              <option key={e.code} value={e.code}>
                {names.event(e.code)} ({e.code})
              </option>
            ))}
          </select>
        )}
      </Field>
      {rules.isLoading ? (
        <LoadingState />
      ) : forEvent.length === 0 ? (
        <EmptyState title={t('rules.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('rules.title')}>
          {forEvent.map((r) => (
            <li
              key={r.id}
              className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <span className="text-sm font-medium">{names.audience(r.audience)}</span>
              {CHANNELS.map((c) => (
                <label key={c} className="flex min-h-11 items-center gap-1 text-sm">
                  <input
                    type="checkbox"
                    checked={r.channels.includes(c)}
                    onChange={() => void toggle(r, c)}
                  />
                  {t(`channel.${c}`)}
                </label>
              ))}
              <label className="ms-auto flex min-h-11 items-center gap-1 text-sm">
                <input
                  type="checkbox"
                  checked={r.is_active}
                  onChange={(e) => void update(r, { is_active: e.target.checked })}
                />
                {t('rules.active')}
              </label>
            </li>
          ))}
        </ul>
      )}
      <form
        className="flex flex-wrap items-end gap-2 rounded-xl border border-line bg-surface p-3"
        onSubmit={(e) => {
          e.preventDefault()
          const value = custom.trim() ? `${audience}${custom.trim()}` : audience
          save
            .mutateAsync({ event_code: event, audience: value, channels: ['IN_APP'] })
            .then(() => {
              toast.success(t('rules.added'))
              setCustom('')
            })
            .catch((err: unknown) => toast.error(apiError(err)))
        }}
      >
        <Field label={t('rules.audience')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={audience}
              onChange={(e) => setAudience(e.target.value)}
            >
              {meta.audiences.map((a) => (
                <option key={a} value={a}>
                  {names.audience(a)}
                </option>
              ))}
              {['ZONE_ROLE:', 'PERMISSION:', 'USER:'].map((a) => (
                <option key={a} value={a}>
                  {t(`rules.kind.${a.slice(0, -1)}`)}…
                </option>
              ))}
            </select>
          )}
        </Field>
        {audience.endsWith(':') ? (
          <TextField
            label={t('rules.value')}
            value={custom}
            onChange={(e) => setCustom(e.target.value)}
            dir="ltr"
          />
        ) : null}
        <Button type="submit" className="min-h-11" disabled={save.isPending}>
          {t('rules.add')}
        </Button>
      </form>
    </div>
  )
}

function LogTab() {
  const { t } = useTranslation('notify')
  const lang = useLang()
  const apiError = useApiError()
  const [draft, setDraft] = useState<LogFilters>(EMPTY_LOG)
  const [filters, setFilters] = useState<LogFilters>(EMPTY_LOG)
  const [page, setPage] = useState(1)
  const q = useLog(filters, page)
  const names = useNotifyNames()
  const resend = useResend()
  const rows = q.data?.results ?? []
  return (
    <div className="grid gap-3">
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          setFilters(draft)
          setPage(1)
        }}
      >
        <TextField
          label={t('log.event')}
          value={draft.event_code}
          onChange={(e) => setDraft({ ...draft, event_code: e.target.value })}
          dir="ltr"
        />
        <Field label={t('log.channel')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.channel}
              onChange={(e) => setDraft({ ...draft, channel: e.target.value })}
            >
              <option value="">—</option>
              {CHANNELS.map((c) => (
                <option key={c} value={c}>
                  {t(`channel.${c}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('log.status')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={draft.status}
              onChange={(e) => setDraft({ ...draft, status: e.target.value })}
            >
              <option value="">—</option>
              {(['QUEUED', 'SENT', 'FAILED'] as const).map((s) => (
                <option key={s} value={s}>
                  {t(`status.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('log.recipient')}
          value={draft.recipient}
          onChange={(e) => setDraft({ ...draft, recipient: e.target.value })}
          dir="ltr"
        />
        <Button type="submit" className="min-h-11">
          {t('log.apply')}
        </Button>
      </form>
      {q.isLoading ? (
        <LoadingState />
      ) : rows.length === 0 ? (
        <EmptyState title={t('log.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('log.title')}>
          {rows.map((m) => (
            <li key={m.id} className="grid gap-1 rounded-xl border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm">{names.event(m.event_code)}</span>
                <span className="font-mono text-xs text-muted">{m.event_code}</span>
                <StatusChip variant="neutral">{t(`channel.${m.channel}`)}</StatusChip>
                <StatusChip
                  variant={
                    m.status === 'SENT' ? 'good' : m.status === 'FAILED' ? 'critical' : 'warning'
                  }
                >
                  {t(`status.${m.status}`)}
                </StatusChip>
                <span className="text-sm" dir="ltr">
                  {m.to_address || m.recipient_name}
                </span>
                <span className="ms-auto text-xs text-muted">
                  {formatDateTime(m.created_at, lang)}
                </span>
              </div>
              <p className="m-0 text-sm font-semibold">{m.subject}</p>
              {m.error ? <p className="m-0 text-xs text-bad">{m.error}</p> : null}
              {m.status === 'QUEUED' && m.attempts > 0 ? (
                <p className="m-0 text-xs text-muted">
                  {t('log.retry', {
                    n: formatNumber(m.attempts, lang),
                    at: formatDateTime(m.next_attempt_at, lang),
                  })}
                </p>
              ) : null}
              {m.channel !== 'IN_APP' && m.status !== 'QUEUED' ? (
                <Button
                  variant="outline"
                  size="sm"
                  className="min-h-11 justify-self-start"
                  disabled={resend.isPending}
                  onClick={() =>
                    resend
                      .mutateAsync(m.id)
                      .then(() => toast.success(t('log.resent')))
                      .catch((e: unknown) => toast.error(apiError(e)))
                  }
                >
                  {t('log.resend')}
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      <Pager total={q.data?.count ?? 0} page={page} onPageChange={setPage} />
    </div>
  )
}

/** Settings → Notifications: templates (bn/en, live preview), event rules, delivery log. */
export default function NotificationSettingsPage() {
  const { t } = useTranslation('notify')
  const access = useAccess()
  const meta = useMeta()
  const tabs = [
    ...(access.has('notification.templates_manage') ? (['templates', 'rules'] as const) : []),
    ...(access.has('notification.log_view') ? (['log'] as const) : []),
  ]
  const [tab, setTab] = useState<(typeof tabs)[number] | ''>('')
  const current = tab || tabs[0] || ''
  return (
    <div className="grid gap-4">
      <PageHeader title={t('settings.title')} subtitle={t('settings.subtitle')} />
      <div role="tablist" aria-label={t('settings.title')} className="flex flex-wrap gap-2">
        {tabs.map((k) => (
          <button
            key={k}
            role="tab"
            aria-selected={current === k}
            onClick={() => setTab(k)}
            className={`min-h-11 rounded-full border px-4 text-sm ${current === k ? 'border-brand bg-brand text-white' : 'border-line bg-surface'}`}
          >
            {t(`tab.${k}`)}
          </button>
        ))}
      </div>
      {meta.isLoading ? (
        <LoadingState />
      ) : !meta.data ? null : current === 'templates' ? (
        <TemplatesTab meta={meta.data} />
      ) : current === 'rules' ? (
        <RulesTab meta={meta.data} />
      ) : current === 'log' ? (
        <LogTab />
      ) : null}
    </div>
  )
}
