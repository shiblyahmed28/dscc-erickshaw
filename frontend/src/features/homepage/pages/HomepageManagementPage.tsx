import { useEffect, useState } from 'react'
import { ExternalLink } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { Label } from '@/shared/components/ui/label'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { useOverview, usePreviewLink, usePublish } from '../api/homepageApi'
import { HistoryPanel } from '../components/HistoryPanel'
import { MediaPanel } from '../components/MediaPanel'
import { NoticesPanel } from '../components/NoticesPanel'
import { PagesPanel } from '../components/PagesPanel'

/**
 * Master settings → Homepage management (হোমপেজ ব্যবস্থাপনা): pages and blocks, the media library,
 * notices, and the draft's publish and history. Edits stay in a draft until published.
 */
export default function HomepageManagementPage() {
  const { t } = useTranslation('homepage')
  const apiError = useApiError()
  const access = useAccess()
  const overview = useOverview()
  const publish = usePublish()
  const preview = usePreviewLink()
  const [note, setNote] = useState('')
  const [token, setToken] = useState('')
  const [previewUrl, setPreviewUrl] = useState('')
  const getToken = preview.mutate
  // a link for the thumbnails in the media library (and the Preview button)
  useEffect(() => {
    getToken(undefined, {
      onSuccess: (r) => {
        setToken(r.token)
        setPreviewUrl(r.url)
      },
    })
  }, [getToken])
  const data = overview.data

  return (
    <div className="grid gap-4">
      <PageHeader kicker={t('crumb')} title={t('title')} subtitle={t('subtitle')} />
      {overview.isLoading ? <LoadingState /> : null}
      {overview.isError ? (
        <ErrorState message={apiError(overview.error)} onRetry={() => void overview.refetch()} />
      ) : null}
      {data ? (
        <>
          <section
            aria-label={t('status.title')}
            className="grid gap-3 rounded-lg border border-line bg-soft p-4 md:grid-cols-[1fr_auto] md:items-end"
          >
            <div className="grid gap-1 text-sm">
              <p className="m-0 font-semibold">
                {data.live_version
                  ? t('status.live', { version: data.live_version })
                  : t('status.neverPublished')}
              </p>
              <p className="m-0" role="status">
                {data.has_changes ? t('status.changes') : t('status.clean')}
              </p>
            </div>
            <div className="flex flex-wrap items-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={!previewUrl}
                onClick={() => window.open(previewUrl, '_blank', 'noopener')}
              >
                <ExternalLink /> {t('status.preview')}
              </Button>
              {access.has('homepage.publish') ? (
                <>
                  <div className="grid gap-1">
                    <Label htmlFor="publish-note" className="text-xs">
                      {t('status.note')}
                    </Label>
                    <Input
                      id="publish-note"
                      value={note}
                      maxLength={300}
                      onChange={(e) => setNote(e.target.value)}
                    />
                  </div>
                  <Button
                    type="button"
                    disabled={!data.has_changes || publish.isPending}
                    onClick={() =>
                      publish.mutate(note, {
                        onSuccess: (v) => {
                          setNote('')
                          toast.success(t('status.published', { version: v.version }))
                        },
                        onError: (e) => toast.error(apiError(e)),
                      })
                    }
                  >
                    {t('status.publish')}
                  </Button>
                </>
              ) : (
                <p className="m-0 text-xs text-muted">{t('status.needPublish')}</p>
              )}
            </div>
          </section>
          <Tabs defaultValue="pages">
            <TabsList variant="line">
              <TabsTrigger value="pages">{t('tabs.pages')}</TabsTrigger>
              <TabsTrigger value="media">{t('tabs.media')}</TabsTrigger>
              <TabsTrigger value="notices">{t('tabs.notices')}</TabsTrigger>
              <TabsTrigger value="history">{t('tabs.history')}</TabsTrigger>
            </TabsList>
            <TabsContent value="pages">
              <PagesPanel overview={data} />
            </TabsContent>
            <TabsContent value="media">
              <MediaPanel overview={data} token={token} />
            </TabsContent>
            <TabsContent value="notices">
              <NoticesPanel overview={data} />
            </TabsContent>
            <TabsContent value="history">
              <HistoryPanel live={data.live_version} />
            </TabsContent>
          </Tabs>
        </>
      ) : null}
    </div>
  )
}
