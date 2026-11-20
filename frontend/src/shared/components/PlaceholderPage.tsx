import { useTranslation } from 'react-i18next'
import { PageHeader } from './PageHeader'

/** Shown for every menu item whose real page arrives in a later sub-phase. */
export function PlaceholderPage({ titleKey, phase }: { titleKey: string; phase: string }) {
  const { t } = useTranslation(['common', 'nav'])
  return (
    <div className="grid gap-4">
      <PageHeader title={t(titleKey)} />
      <div className="rounded-xl border border-line bg-surface p-6 text-muted">
        {t('common:placeholder.arrives', { phase })}
      </div>
    </div>
  )
}
