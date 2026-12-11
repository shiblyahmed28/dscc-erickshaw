import { radioKeys } from '@/shared/components/radioKeys'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { useApiError } from '@/shared/api/useApiError'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { UI_STYLES, type UiStyle } from '@/shared/style/styles'
import { cn } from '@/shared/utils/cn'
import { useThemes } from '../api/appearanceApi'
import { DefaultStylePanel } from '../components/DefaultStylePanel'
import { StyleEditor } from '../components/StyleEditor'

/** Master settings → Appearance (চেহারা ও রং): the look of each style, edited live, published only
 * when the text stays readable. */
export default function AppearancePage() {
  const { t } = useTranslation('settings')
  const { t: tc } = useTranslation('common')
  const apiError = useApiError()
  const themes = useThemes()
  const [style, setStyle] = useState<UiStyle>('poth')
  return (
    <div className="grid gap-4">
      <PageHeader
        kicker={t('appearance.crumb')}
        title={t('appearance.title')}
        subtitle={t('appearance.subtitle')}
      />
      <Tabs defaultValue="look">
        <TabsList variant="line">
          <TabsTrigger value="look">{t('appearance.tabs.look')}</TabsTrigger>
          <TabsTrigger value="images">{t('appearance.tabs.images')}</TabsTrigger>
        </TabsList>
        <TabsContent value="look" className="grid gap-4">
          <DefaultStylePanel />
          {themes.isLoading ? <LoadingState /> : null}
          {themes.isError ? (
            <ErrorState message={apiError(themes.error)} onRetry={() => void themes.refetch()} />
          ) : null}
          {themes.data ? (
            <>
              <div
                role="radiogroup"
                aria-label={t('appearance.editing')}
                className="flex flex-wrap gap-2"
              >
                {UI_STYLES.map((id) => (
                  <button
                    key={id}
                    type="button"
                    role="radio"
                    onKeyDown={radioKeys}
                    aria-checked={style === id}
                    onClick={() => setStyle(id)}
                    className={cn(
                      'min-h-11 rounded-lg border px-4 text-sm',
                      style === id ? 'border-ink bg-soft font-semibold' : 'border-line',
                    )}
                  >
                    {tc(`style.${id}`)}
                  </button>
                ))}
              </div>
              {style === 'classic' ? (
                <p className="m-0 text-sm text-muted">{t('appearance.classicNote')}</p>
              ) : null}
              <StyleEditor key={style} style={style} meta={themes.data} />
            </>
          ) : null}
        </TabsContent>
        <TabsContent value="images" className="grid gap-2">
          <p className="m-0 text-sm">{t('appearance.images.text')}</p>
          <Link to="/settings" className="text-brand underline">
            {t('appearance.images.link')}
          </Link>
        </TabsContent>
      </Tabs>
    </div>
  )
}
