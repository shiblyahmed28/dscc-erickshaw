import { useEffect, useRef, useState } from 'react'
import { Bell } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { useInbox, useMarkAllRead, useMarkRead } from '../api/notifyApi'
import { toRoute } from '../lib/route'
import type { InboxItem, Portal } from '../types'

/** The bell: unread badge (polled every minute), the latest ten, "mark all read". */
export function NotificationBell({ portal }: { portal: Portal }) {
  const { t } = useTranslation('notify')
  const lang = useLang()
  const navigate = useNavigate()
  const inbox = useInbox(portal, { limit: 10, poll: true })
  const markRead = useMarkRead(portal)
  const markAll = useMarkAllRead(portal)
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const unread = inbox.data?.unread ?? 0

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', esc)
    }
  }, [open])

  const openItem = (m: InboxItem) => {
    if (!m.read_at) markRead.mutate(m.id)
    setOpen(false)
    if (m.link) void navigate(toRoute(m.link, portal))
  }

  return (
    <div ref={box} className="relative print:hidden">
      <button
        type="button"
        aria-label={t('bell.label', { n: formatNumber(unread, lang) })}
        aria-expanded={open}
        aria-haspopup="true"
        onClick={() => setOpen((o) => !o)}
        className="relative grid size-11 place-items-center rounded-lg hover:bg-white/10"
      >
        <Bell aria-hidden className="size-5" />
        {unread > 0 ? (
          <span
            data-testid="bell-count"
            className="absolute end-1 top-1 inline-grid min-w-5 place-items-center rounded-full bg-accent px-1 text-[11px] font-semibold text-white"
          >
            {unread > 99 ? `${formatNumber(99, lang)}+` : formatNumber(unread, lang)}
          </span>
        ) : null}
      </button>
      {open ? (
        <div
          role="menu"
          aria-label={t('title')}
          className="absolute end-0 z-30 mt-1 grid w-[min(92vw,380px)] gap-1 rounded-xl border border-line bg-surface p-2 text-ink shadow-lg"
        >
          <div className="flex items-center justify-between px-2 py-1">
            <strong className="text-sm">{t('title')}</strong>
            <button
              type="button"
              className="min-h-9 text-xs text-brand disabled:opacity-50"
              disabled={unread === 0 || markAll.isPending}
              onClick={() => markAll.mutate()}
            >
              {t('markAll')}
            </button>
          </div>
          {(inbox.data?.results ?? []).length === 0 ? (
            <p className="m-0 px-2 py-3 text-sm text-muted">{t('empty')}</p>
          ) : (
            <ul className="m-0 grid max-h-[60vh] list-none gap-1 overflow-auto p-0">
              {(inbox.data?.results ?? []).map((m) => (
                <li key={m.id}>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => openItem(m)}
                    className={cn(
                      'grid w-full min-h-11 gap-0.5 rounded-lg px-2 py-1.5 text-start hover:bg-soft',
                      !m.read_at && 'bg-brand/5',
                    )}
                  >
                    <span className={cn('text-sm', !m.read_at && 'font-semibold')}>
                      {m.subject}
                    </span>
                    <span className="line-clamp-2 text-xs text-muted">{m.body}</span>
                    <span className="text-[11px] text-muted">
                      {formatDateTime(m.created_at, lang)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          <Link
            to="/notifications"
            onClick={() => setOpen(false)}
            className="min-h-11 rounded-lg px-2 py-2 text-center text-sm text-brand"
          >
            {t('seeAll')}
          </Link>
        </div>
      ) : null}
    </div>
  )
}
