import { useTranslation } from 'react-i18next'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { BaseMap } from '@/shared/map/BaseMap'
import { boundsOf, EMPTY_COLLECTION } from '@/shared/map/geo'
import { ZoneLayer } from '@/shared/map/ZoneLayer'
import { useZones, useZonesGeoJson } from '../api/geoApi'
import { AdminZonesSection } from '../components/AdminZonesSection'
import { AreasSection } from '../components/AreasSection'
import { LayerSection } from '../components/LayerSection'
import { UnlistedAreasSection } from '../components/UnlistedAreasSection'
import { WardsSection } from '../components/WardsSection'
import { ZoneCard } from '../components/ZoneCard'

function ZonesTab() {
  const { t } = useTranslation('geo')
  const apiError = useApiError()
  const zones = useZones()
  const shapes = useZonesGeoJson()
  if (zones.isLoading) return <LoadingState />
  if (zones.isError)
    return <ErrorState message={apiError(zones.error)} onRetry={() => void zones.refetch()} />
  const data = shapes.data ?? EMPTY_COLLECTION
  return (
    <div className="grid gap-6">
      <section className="grid gap-3">
        <h3 className="m-0 text-lg font-semibold">{t('zones.title')}</h3>
        <BaseMap bounds={boundsOf(data)} label={t('zones.title')}>
          <ZoneLayer data={data} />
        </BaseMap>
        {(zones.data ?? []).length === 0 ? (
          <p className="m-0 text-muted">{t('zones.empty')}</p>
        ) : (
          <div className="grid gap-4 xl:grid-cols-2">
            {(zones.data ?? []).map((z) => (
              <ZoneCard key={`${z.id}:${z.colour_hex}:${z.name_en}`} zone={z} />
            ))}
          </div>
        )}
      </section>
      <WardsSection />
    </div>
  )
}

/** Settings → Geography: zones & wards, routes, restricted roads, slow areas. */
export default function GeographyPage() {
  const { t } = useTranslation('geo')
  return (
    <div className="grid gap-4">
      <PageHeader title={t('title')} subtitle={t('subtitle')} />
      <p className="m-0 text-sm text-muted">{t('sampleNote')}</p>
      <Tabs defaultValue="zones">
        {/* seven tabs do not fit a phone: this row scrolls, the page does not */}
        <div className="max-w-full overflow-x-auto">
          <TabsList>
            <TabsTrigger value="zones">{t('tabs.zones')}</TabsTrigger>
            <TabsTrigger value="routes">{t('tabs.routes')}</TabsTrigger>
            <TabsTrigger value="roads">{t('tabs.roads')}</TabsTrigger>
            <TabsTrigger value="slow">{t('tabs.slow')}</TabsTrigger>
            <TabsTrigger value="admin">{t('tabs.admin')}</TabsTrigger>
            <TabsTrigger value="areas">{t('tabs.areas')}</TabsTrigger>
            <TabsTrigger value="unlisted">{t('tabs.unlisted')}</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="zones" className="pt-3">
          <ZonesTab />
        </TabsContent>
        <TabsContent value="routes" className="pt-3">
          <LayerSection kind="routes" />
        </TabsContent>
        <TabsContent value="roads" className="pt-3">
          <LayerSection kind="restricted-roads" />
        </TabsContent>
        <TabsContent value="slow" className="pt-3">
          <LayerSection kind="slow-areas" />
        </TabsContent>
        <TabsContent value="admin" className="pt-3">
          <AdminZonesSection />
        </TabsContent>
        <TabsContent value="areas" className="pt-3">
          <AreasSection />
        </TabsContent>
        <TabsContent value="unlisted" className="pt-3">
          <UnlistedAreasSection />
        </TabsContent>
      </Tabs>
    </div>
  )
}
