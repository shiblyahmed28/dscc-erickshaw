import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Can } from '@/shared/auth/Can'
import { PageHeader } from '@/shared/components/PageHeader'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { AllocationsTab } from '../components/AllocationsTab'
import { BatchesTab } from '../components/BatchesTab'
import { CheckTab } from '../components/CheckTab'
import { EventsTab } from '../components/EventsTab'
import { PlatesTab } from '../components/PlatesTab'
import { ReadersTab } from '../components/ReadersTab'
import { TagsTab } from '../components/TagsTab'

/** The registry of smart plates and chassis chips (X13.1): batches, tags, history, and a check. */
export default function TagsPage() {
  const { t } = useTranslation('tags')
  const [tab, setTab] = useState('batches')
  const [tag, setTag] = useState<{ id: string; uid: string } | null>(null)
  return (
    <div className="grid gap-4">
      <PageHeader title={t('title')} subtitle={t('subtitle')} />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="h-auto max-w-full flex-wrap justify-start">
          <TabsTrigger value="batches">{t('tabs.batches')}</TabsTrigger>
          <TabsTrigger value="tags">{t('tabs.tags')}</TabsTrigger>
          <TabsTrigger value="events">{t('tabs.events')}</TabsTrigger>
          <Can perm="tags.allocate">
            <TabsTrigger value="allocations">{t('tabs.allocations')}</TabsTrigger>
          </Can>
          <Can perm="tags.plate_desk">
            <TabsTrigger value="plates">{t('tabs.plates')}</TabsTrigger>
          </Can>
          <Can perm="tags.manage_readers">
            <TabsTrigger value="readers">{t('tabs.readers')}</TabsTrigger>
          </Can>
          <Can perm="tags.verify">
            <TabsTrigger value="check">{t('tabs.check')}</TabsTrigger>
          </Can>
        </TabsList>
        <TabsContent value="batches">
          <BatchesTab />
        </TabsContent>
        <TabsContent value="tags">
          <TagsTab
            onHistory={(row) => {
              setTag({ id: row.id, uid: row.uid })
              setTab('events')
            }}
          />
        </TabsContent>
        <TabsContent value="events">
          <EventsTab tag={tag} onClearTag={() => setTag(null)} />
        </TabsContent>
        <TabsContent value="allocations">
          <AllocationsTab />
        </TabsContent>
        <TabsContent value="plates">
          <PlatesTab />
        </TabsContent>
        <TabsContent value="readers">
          <ReadersTab />
        </TabsContent>
        <TabsContent value="check">
          <CheckTab />
        </TabsContent>
      </Tabs>
    </div>
  )
}
