import { useId, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

/** The head of a file (নথি): file number, the service, a meta line and the stamp. */
export function FileHead({
  fileNo,
  line,
  meta,
  stamp,
  actions,
}: {
  fileNo: string
  line: string
  meta: { label: string; value: ReactNode }[]
  stamp?: { n: number; m: number } | null
  actions?: ReactNode
}) {
  const { t } = useTranslation('common')
  const lang = useLang()
  return (
    <header
      data-slot="file-head"
      className="grid items-start gap-4 border border-line border-t-4 border-t-ink bg-surface px-5 py-4 sm:grid-cols-[1fr_auto]"
    >
      <div className="grid gap-1">
        <p className="m-0 text-[0.82rem] font-semibold text-muted">{line}</p>
        <h2
          className="m-0 text-[1.6rem] leading-tight font-normal"
          style={{ fontFamily: 'var(--font-num)' }}
        >
          {fileNo}
        </h2>
        <dl className="m-0 flex flex-wrap gap-x-5 gap-y-1 text-[0.88rem] text-muted">
          {meta.map((m) => (
            <div key={m.label} className="flex gap-1.5">
              <dt>{m.label}:</dt>
              <dd className="m-0 font-semibold text-ink">{m.value}</dd>
            </div>
          ))}
        </dl>
        {actions ? <div className="mt-2 flex flex-wrap gap-2">{actions}</div> : null}
      </div>
      {stamp ? (
        <div
          data-slot="file-stamp"
          role="img"
          aria-label={t('nothi.stamp', {
            n: formatNumber(stamp.n, lang),
            m: formatNumber(stamp.m, lang),
          })}
          className="grid size-[104px] -rotate-[8deg] place-items-center rounded-full border-[3px] border-double border-warn text-center text-[0.9rem] leading-tight font-bold text-warn max-[700px]:size-20"
        >
          {t('nothi.stamp', { n: formatNumber(stamp.n, lang), m: formatNumber(stamp.m, lang) })}
        </div>
      ) : null}
    </header>
  )
}

export interface FolderTab {
  id: string
  label: string
  /** Empty folders are left out. */
  hidden?: boolean
  content: ReactNode
}

/** The folder tabs of a file: the sections the page already has, a tab each, none when empty. */
export function FileFolder({
  tabs,
  side,
  initial,
}: {
  tabs: FolderTab[]
  side: ReactNode
  /** The tab it opens on; the first one when it is left out or has nothing in it. */
  initial?: string
}) {
  const base = useId()
  const shown = tabs.filter((tab) => !tab.hidden)
  const [chosen, setChosen] = useState(initial)
  const current = shown.find((tab) => tab.id === chosen) ?? shown[0]
  return (
    <div data-slot="file-folder">
      <div role="tablist" className="flex overflow-x-auto border-b border-line">
        {shown.map((tab) => (
          <button
            key={tab.id}
            id={`${base}-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={tab.id === current?.id}
            aria-controls={`${base}-panel`}
            onClick={() => setChosen(tab.id)}
            className={cn(
              '-mb-px min-h-11 rounded-t-[3px] border border-transparent border-b-0 bg-transparent px-4 text-[0.92rem] whitespace-nowrap text-muted',
              tab.id === current?.id && 'border-line bg-surface font-semibold text-ink',
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="grid border border-t-0 border-line bg-surface lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <div
          id={`${base}-panel`}
          role="tabpanel"
          aria-labelledby={current ? `${base}-${current.id}` : undefined}
          className="grid content-start gap-4 border-line p-5 lg:border-r"
        >
          {current?.content}
        </div>
        <div className="grid content-start gap-4 bg-soft p-5">{side}</div>
      </div>
    </div>
  )
}

export interface Note {
  id: string
  who: string
  when: string
  text: string
  current?: boolean
  /** A step still to come: shown faded. */
  upcoming?: boolean
}

/** The নোটশিট: the file's history as numbered notes, oldest first, the open one marked. */
export function NoteSheet({ notes, title }: { notes: Note[]; title: string }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  return (
    <section aria-label={title} data-slot="note-sheet" className="grid gap-1">
      <h3 className="m-0 text-[1.15rem] font-normal" style={{ fontFamily: 'var(--font-head)' }}>
        {title}
      </h3>
      {notes.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('nothi.noNotes')}</p>
      ) : (
        <ol className="m-0 mt-2 grid list-none gap-0 p-0">
          {notes.map((n, i) => (
            <li
              key={n.id}
              className={cn(
                'relative border-l border-line pb-3.5 ps-4 ms-3',
                n.current && 'font-medium',
                n.upcoming && 'opacity-60',
              )}
            >
              <span
                aria-hidden
                className="absolute -start-3 top-0 w-5 bg-soft text-end text-[0.8rem] text-muted"
                style={{ fontFamily: 'var(--font-head)' }}
              >
                {formatNumber(i + 1, lang)}
              </span>
              <div className={cn('text-[0.92rem] font-semibold', n.current && 'text-warn')}>
                {n.who}
                <span className="ms-1.5 text-[0.8rem] font-normal text-muted">{n.when}</span>
              </div>
              {n.text ? <p className="m-0 mt-0.5 text-[0.9rem] text-muted">{n.text}</p> : null}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}

/** The সিদ্ধান্ত (decision) box: the page's own decision panel, under a heavy rule. */
export function DecisionBox({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section
      aria-label={title}
      data-slot="decision-box"
      className="grid gap-2 border border-ink bg-surface p-3.5"
    >
      <h4 className="m-0 text-[1.05rem] font-normal" style={{ fontFamily: 'var(--font-head)' }}>
        {title}
      </h4>
      {children}
    </section>
  )
}
