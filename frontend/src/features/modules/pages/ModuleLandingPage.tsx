import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { MODULES, OFFICER_MENU, type ModuleCode } from '@/apps/officer/menu'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { useMe } from '@/shared/auth/useMe'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { itemVisible } from '@/shared/layout/menuFilter'
import { NotFoundPage } from '@/shared/pages/ErrorPages'

type Summary = components['schemas']['ModuleSummary']

function Landing({ module }: { module: ModuleCode }) {
  const { t } = useTranslation('nav')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const me = useMe()
  const q = useQuery({
    queryKey: ['module-summary', module],
    queryFn: () => apiFetch<Summary>(`/reports/modules/${module}/`),
  })
  // every page of the module the user may open, whatever menu group it sits in
  const pages = OFFICER_MENU.flatMap((g) => g.items).filter(
    (item) =>
      item.module === module &&
      item.path !== '/' &&
      itemVisible(item, access.has, me.data?.organisation?.kind, me.data?.is_super_admin === true),
  )
  return (
    <div className="grid gap-4">
      <PageHeader title={t(`group.${module}`)} />
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (q.data?.counts.length ?? 0) > 0 ? (
        <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2 xl:grid-cols-3">
          {q.data?.counts.map((c) => (
            <li key={c.key}>
              <Link
                to={c.path}
                className="grid min-h-24 content-start gap-1 rounded-xl border border-line bg-surface p-4 text-inherit no-underline hover:bg-soft"
              >
                <span className="text-sm text-muted">{t(`count.${c.key}`)}</span>
                <span className="text-2xl font-semibold">{formatNumber(c.value, lang)}</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
      <section className="grid gap-2" aria-labelledby="module-pages">
        <h2 id="module-pages" className="m-0 text-base font-semibold">
          {t('module.pages')}
        </h2>
        {pages.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('module.noPages')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0 sm:grid-cols-2 xl:grid-cols-3">
            {pages.map(({ key, path, icon: Icon }) => (
              <li key={key}>
                <Link
                  to={path}
                  className="flex min-h-11 items-center gap-2 rounded-lg border border-line bg-surface px-3 text-inherit no-underline hover:bg-soft"
                >
                  <Icon aria-hidden className="size-[18px] flex-none text-brand" />
                  {t(`item.${key}`)}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

/** `/modules/:module` (X3.5): the module's key counts and pages. What it shows is gated figure by
 * figure and page by page, so it has no permission of its own. */
export default function ModuleLandingPage() {
  const { module = '' } = useParams()
  if (!(MODULES as readonly string[]).includes(module)) return <NotFoundPage />
  return <Landing key={module} module={module as ModuleCode} />
}
