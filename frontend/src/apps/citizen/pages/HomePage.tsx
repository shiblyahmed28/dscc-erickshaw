import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/shared/components/PageHeader'
import { LoadingState } from '@/shared/components/LoadingState'
import { displayName, useMe } from '@/shared/auth/useMe'
import { useLang } from '@/shared/i18n/useLang'

/** Protected citizen home (placeholder until P3.1). */
export default function HomePage() {
  const { t } = useTranslation(['auth', 'common'])
  const lang = useLang()
  const me = useMe()
  if (me.isPending) return <LoadingState />
  const name = displayName(me.data, lang)
  return (
    <div className="grid gap-4">
      <PageHeader title={t('auth:home.welcome', { name })} subtitle={t('auth:home.intro')} />
      <div className="rounded-xl border border-line bg-surface p-6 text-muted">
        {t('common:placeholder.arrives', { phase: 'P3.1' })}
      </div>
    </div>
  )
}
