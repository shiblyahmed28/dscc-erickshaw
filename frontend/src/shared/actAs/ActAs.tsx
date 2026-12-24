import { useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import type { ActAsKind } from '@/shared/api/actAs'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { useMe } from '@/shared/auth/useMe'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { useLang } from '@/shared/i18n/useLang'
import { useActAs, useChoose } from './useActAs'

interface Row {
  id: string
  name_bn: string
  name_en: string
  code?: string
  contact?: string
  has_profile?: boolean
}

const SOURCE: Record<ActAsKind, string> = {
  citizen: '/iam/act-as/citizens/',
  manufacturer: '/iam/act-as/manufacturers/',
}

/** Pick who to act as. Citizens are searched by name, email or mobile. */
export function ActAsPicker({ kind }: { kind: ActAsKind }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const choose = useChoose(kind)
  const [q, setQ] = useState('')
  const rows = useQuery({
    queryKey: ['act-as', kind, q],
    queryFn: () => apiFetch<Row[]>(`${SOURCE[kind]}${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  })
  const name = (r: Row) => (lang === 'bn' ? r.name_bn || r.name_en : r.name_en || r.name_bn)
  return (
    <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4">
      <h2 className="m-0 text-lg font-semibold">{t(`actAs.${kind}.title`)}</h2>
      <p className="m-0 text-sm text-muted">{t(`actAs.${kind}.help`)}</p>
      {kind === 'citizen' ? (
        <Input
          aria-label={t('actAs.search')}
          placeholder={t('actAs.search')}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="h-11"
        />
      ) : null}
      {rows.isPending ? <LoadingState /> : null}
      {rows.isError ? (
        <ErrorState message={apiError(rows.error)} onRetry={() => void rows.refetch()} />
      ) : null}
      {rows.data?.length === 0 ? <p className="m-0 text-sm">{t('actAs.none')}</p> : null}
      <ul className="m-0 grid list-none gap-2 p-0">
        {(rows.data ?? []).map((r) => (
          <li key={r.id}>
            <button
              type="button"
              onClick={() =>
                choose({
                  id: r.id,
                  label: [name(r), r.code ?? r.contact].filter(Boolean).join(' · '),
                  name: name(r),
                })
              }
              className="flex min-h-11 w-full items-center gap-2 rounded-xl border border-line p-3 text-start hover:bg-soft"
            >
              <strong>{name(r)}</strong>
              <span className="text-xs text-muted">{r.code ?? r.contact}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** "You are acting as …" with a way back. */
export function ActAsBanner({ kind }: { kind: ActAsKind }) {
  const { t } = useTranslation('common')
  const choice = useActAs(kind)
  const choose = useChoose(kind)
  if (!choice) return null
  return (
    <div
      role="status"
      className="flex flex-wrap items-center gap-3 rounded-2xl border border-warn bg-warn/10 p-3 text-sm"
    >
      <span>{t(`actAs.${kind}.banner`, { who: choice.label })}</span>
      <Button size="sm" variant="outline" onClick={() => choose(null)}>
        {t('actAs.stop')}
      </Button>
    </div>
  )
}

/** For the super admin: the picker until someone is chosen, then the banner and the page. Everybody
 * else sees the page as it is. */
export function ActAsGate({ kind, children }: { kind: ActAsKind; children: ReactNode }) {
  const me = useMe()
  const choice = useActAs(kind)
  if (me.isPending) return <LoadingState />
  if (me.data?.is_super_admin !== true) return <>{children}</>
  if (!choice) return <ActAsPicker kind={kind} />
  return (
    <div className="grid gap-4">
      <ActAsBanner kind={kind} />
      {children}
    </div>
  )
}
