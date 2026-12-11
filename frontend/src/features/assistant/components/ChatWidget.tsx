import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { MessageCircle, Send, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { isApiError } from '@/shared/api/errors'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { useAsk } from '../api/assistantApi'
import { isSitePage, safePath, sitePageHref } from '../lib/safePath'
import { MAX_MESSAGE_LENGTH, type ChatMessage, type Portal } from '../types'

/**
 * The help assistant: a button at the corner and a small chat window. It answers from the rule
 * engine on the server (no AI model); the page keeps no history, so closing the window and
 * reopening it starts again. Keyboard: the button opens it, the field is focused, Esc closes it
 * and the focus goes back to the button. No third-party script.
 */
export function ChatWidget({ portal }: { portal: Portal }) {
  const { t } = useTranslation('assistant')
  const lang = useLang()
  const ask = useAsk(portal)
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const next = useRef(1)
  const button = useRef<HTMLButtonElement>(null)
  const field = useRef<HTMLInputElement>(null)
  const end = useRef<HTMLDivElement>(null)
  const titleId = useId()
  const windowId = useId()

  useEffect(() => {
    if (!open) return
    field.current?.focus()
    const esc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      setOpen(false)
      button.current?.focus()
    }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [open])
  useEffect(() => {
    if (typeof end.current?.scrollIntoView === 'function')
      end.current.scrollIntoView({ block: 'end' })
  }, [messages, ask.isPending])

  const close = () => {
    setOpen(false)
    button.current?.focus()
  }

  const push = (m: Omit<ChatMessage, 'id'>) =>
    setMessages((all) => [...all, { ...m, id: next.current++ }])

  const send = (raw: string) => {
    const message = raw.trim().slice(0, MAX_MESSAGE_LENGTH)
    if (!message || ask.isPending) return
    push({ from: 'user', text: message, chips: [], links: [] })
    setText('')
    ask.mutate(
      { message, lang },
      {
        onSuccess: (reply) =>
          push({
            from: 'assistant',
            text: reply.text,
            chips: reply.quick_replies,
            links: reply.links.flatMap((l) => {
              const path = safePath(l.path)
              return path ? [{ label: l.label, path }] : []
            }),
          }),
        onError: (error) =>
          push({
            from: 'assistant',
            text: isApiError(error) && error.status === 429 ? t('tooMany') : t('failed'),
            chips: [],
            links: [],
          }),
      },
    )
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    send(text)
  }
  const starters = t(`starters.${portal}`, { returnObjects: true }) as string[]
  const lastAssistant = [...messages].reverse().find((m) => m.from === 'assistant')

  return (
    <div className="print:hidden" data-testid="assistant-widget">
      {open ? (
        <div
          id={windowId}
          role="dialog"
          aria-labelledby={titleId}
          data-slot="assistant-window"
          className="fixed end-2 bottom-20 z-40 flex h-[min(70vh,560px)] w-[min(calc(100vw-1rem),380px)] flex-col overflow-hidden rounded-xl border border-line bg-surface text-ink shadow-lg"
        >
          <div className="flex items-center gap-2 bg-top px-3 py-2 text-top-ink">
            <span className="grid flex-1">
              <strong id={titleId} className="text-sm">
                {t('title')}
              </strong>
              {portal === 'officer' ? <span className="text-xs">{t('officerLabel')}</span> : null}
            </span>
            <button
              type="button"
              aria-label={t('close')}
              onClick={close}
              className="grid size-11 place-items-center rounded-lg hover:bg-white/10"
            >
              <X aria-hidden className="size-5" />
            </button>
          </div>

          <div
            role="log"
            aria-live="polite"
            aria-label={t('log')}
            className="flex flex-1 flex-col gap-2 overflow-y-auto p-3"
          >
            <Bubble from="assistant">
              {portal === 'officer' ? t('welcomeOfficer') : t('welcome')}
            </Bubble>
            {messages.length === 0 ? (
              <Chips items={starters} onPick={send} disabled={ask.isPending} />
            ) : null}
            {messages.map((m) => (
              <div key={m.id} className="grid gap-1.5">
                <Bubble from={m.from}>{m.text}</Bubble>
                {m.links.length > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {m.links.map((l) =>
                      isSitePage(l.path) ? (
                        <a key={l.path} href={sitePageHref(l.path)} className={LINK_CLASS}>
                          {l.label}
                        </a>
                      ) : (
                        <Link key={l.path} to={l.path} onClick={close} className={LINK_CLASS}>
                          {l.label}
                        </Link>
                      ),
                    )}
                  </div>
                ) : null}
                {m === lastAssistant && m.chips.length > 0 ? (
                  <Chips items={m.chips} onPick={send} disabled={ask.isPending} />
                ) : null}
              </div>
            ))}
            {ask.isPending ? (
              <div role="status" className="flex w-fit gap-1 rounded-xl bg-soft px-3 py-2">
                <span className="sr-only">{t('typing')}</span>
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    aria-hidden
                    className="size-2 animate-bounce rounded-full bg-muted"
                    style={{ animationDelay: `${i * 120}ms` }}
                  />
                ))}
              </div>
            ) : null}
            <div ref={end} />
          </div>

          <form onSubmit={onSubmit} className="flex items-center gap-2 border-t border-line p-2">
            <label htmlFor={`${windowId}-q`} className="sr-only">
              {t('field')}
            </label>
            <input
              id={`${windowId}-q`}
              ref={field}
              value={text}
              maxLength={MAX_MESSAGE_LENGTH}
              onChange={(e) => setText(e.target.value)}
              placeholder={t('placeholder')}
              autoComplete="off"
              className="min-h-11 min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 text-sm"
            />
            <button
              type="submit"
              aria-label={t('send')}
              disabled={ask.isPending || text.trim() === ''}
              className="grid size-11 shrink-0 place-items-center rounded-lg bg-brand text-primary-foreground disabled:opacity-50"
            >
              <Send aria-hidden className="size-5" />
            </button>
          </form>
        </div>
      ) : null}

      <button
        ref={button}
        type="button"
        aria-label={open ? t('close') : t('open')}
        aria-expanded={open}
        aria-controls={open ? windowId : undefined}
        onClick={() => (open ? close() : setOpen(true))}
        data-slot="assistant-button"
        className="fixed end-3 bottom-3 z-40 grid size-14 place-items-center rounded-full bg-brand text-primary-foreground shadow-lg"
      >
        <MessageCircle aria-hidden className="size-6" />
      </button>
    </div>
  )
}

const LINK_CLASS =
  'inline-flex min-h-11 items-center rounded-lg bg-brand px-3 text-sm text-primary-foreground'

function Bubble({ from, children }: { from: 'user' | 'assistant'; children: string }) {
  return (
    <p
      className={cn(
        'm-0 max-w-[88%] whitespace-pre-line rounded-xl px-3 py-2 text-sm',
        from === 'user' ? 'ms-auto bg-brand text-primary-foreground' : 'bg-soft',
      )}
    >
      {children}
    </p>
  )
}

function Chips({
  items,
  onPick,
  disabled,
}: {
  items: string[]
  onPick: (q: string) => void
  disabled: boolean
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((q) => (
        <button
          key={q}
          type="button"
          data-testid="assistant-chip"
          disabled={disabled}
          onClick={() => onPick(q)}
          className="min-h-11 rounded-full border border-brand px-3 text-start text-sm text-brand hover:bg-soft disabled:opacity-50"
        >
          {q}
        </button>
      ))}
    </div>
  )
}
