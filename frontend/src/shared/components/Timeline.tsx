import {
  Camera,
  CircleDot,
  CreditCard,
  FileText,
  GraduationCap,
  Home,
  Send,
  Truck,
  User,
  Users,
  type LucideIcon,
} from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { RecordLink } from '@/shared/auth/RecordLink'
import { formatDateTime, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { Button } from './ui/button'

export interface TimelineEntry {
  at: string
  kind: string
  title_bn: string
  title_en: string
  actor: { id: string; name_bn: string; name_en: string } | null
  link: string | null
}

const ICONS: Record<string, LucideIcon> = {
  vehicle: Truck,
  owner: User,
  driver: Users,
  garage: Home,
  photo: Camera,
  person: User,
  document: FileText,
  training: GraduationCap,
  card: CreditCard,
  application: Send,
}

interface Props {
  items: TimelineEntry[]
  hasMore?: boolean
  loadingMore?: boolean
  onLoadMore?: () => void
}

/** Newest first. Every entry has an icon, a title and the time in the page language. */
export function Timeline({ items, hasMore, loadingMore, onLoadMore }: Props) {
  const { t } = useTranslation('common')
  const lang = useLang()
  if (items.length === 0) return <p className="m-0 text-sm text-muted">{t('timeline.empty')}</p>
  return (
    <div className="grid gap-3">
      <ol className="m-0 grid list-none gap-3 p-0">
        {items.map((item, i) => {
          const Icon = ICONS[item.kind] ?? CircleDot
          const title = pickLang(item as unknown as Record<string, unknown>, 'title', lang)
          return (
            <li key={`${item.at}-${i}`} className="grid grid-cols-[28px_1fr] gap-2">
              <span className="mt-0.5 grid size-7 place-items-center rounded-full bg-soft text-muted">
                <Icon aria-hidden className="size-4" />
              </span>
              <div>
                <p className="m-0 text-sm font-semibold">
                  {item.link ? <RecordLink to={item.link}>{title}</RecordLink> : title}
                </p>
                <p className="m-0 text-xs text-muted">
                  <time dateTime={item.at}>{formatDateTime(item.at, lang)}</time>
                  {item.actor
                    ? ` · ${pickLang(item.actor as unknown as Record<string, unknown>, 'name', lang)}`
                    : ''}
                </p>
              </div>
            </li>
          )
        })}
      </ol>
      {hasMore ? (
        <Button variant="outline" size="sm" disabled={loadingMore} onClick={onLoadMore}>
          {t('timeline.more')}
        </Button>
      ) : null}
    </div>
  )
}
