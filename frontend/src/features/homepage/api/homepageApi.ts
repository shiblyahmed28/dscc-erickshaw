import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type {
  BlockData,
  BlockType,
  HomeBlock,
  HomeMedia,
  HomeNotice,
  HomePage,
  Overview,
  VersionRow,
} from '../types'

const KEY = ['homepage', 'overview'] as const
const VERSIONS = ['homepage', 'versions'] as const
const ROOT = '/homepage'

/** The draft: every page with its blocks, the media library, the notices and what is live. */
export function useOverview() {
  return useQuery({
    queryKey: KEY,
    queryFn: () => apiFetch<Overview>(`${ROOT}/overview/`),
  })
}

export function useVersions(enabled = true) {
  return useQuery({
    queryKey: VERSIONS,
    queryFn: () => apiFetch<{ versions: VersionRow[] }>(`${ROOT}/versions/`),
    enabled,
  })
}

/** Every write refreshes the draft (and the history after a publish or a restore). */
function useWrite<TVars, TOut = unknown>(fn: (v: TVars) => Promise<TOut>, alsoVersions = false) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: KEY })
      if (alsoVersions) await qc.invalidateQueries({ queryKey: VERSIONS })
    },
  })
}

export type PageInput = Partial<
  Pick<
    HomePage,
    | 'slug'
    | 'title_bn'
    | 'title_en'
    | 'summary_bn'
    | 'summary_en'
    | 'colour'
    | 'icon'
    | 'menu'
    | 'is_visible'
    | 'apply_path'
  >
> & { kind?: 'SERVICE' | 'PAGE' }

export const useCreatePage = () =>
  useWrite((v: PageInput) => apiFetch<HomePage>(`${ROOT}/pages/`, { method: 'POST', body: v }))

export const useUpdatePage = () =>
  useWrite((v: { id: string; values: PageInput }) =>
    apiFetch<HomePage>(`${ROOT}/pages/${v.id}/`, { method: 'PATCH', body: v.values }),
  )

export const useDeletePage = () =>
  useWrite((id: string) => apiFetch<void>(`${ROOT}/pages/${id}/`, { method: 'DELETE' }))

export const useReorderPages = () =>
  useWrite((ids: string[]) =>
    apiFetch<{ ok: boolean }>(`${ROOT}/pages/reorder/`, { method: 'POST', body: { ids } }),
  )

export const useAddBlock = () =>
  useWrite((v: { page: string; type: BlockType; data: BlockData }) =>
    apiFetch<HomeBlock>(`${ROOT}/pages/${v.page}/blocks/`, {
      method: 'POST',
      body: { type: v.type, data: v.data },
    }),
  )

export const useUpdateBlock = () =>
  useWrite((v: { id: string; data?: BlockData; is_visible?: boolean }) =>
    apiFetch<HomeBlock>(`${ROOT}/blocks/${v.id}/`, {
      method: 'PATCH',
      body: { data: v.data, is_visible: v.is_visible },
    }),
  )

export const useDeleteBlock = () =>
  useWrite((id: string) => apiFetch<void>(`${ROOT}/blocks/${id}/`, { method: 'DELETE' }))

export const useReorderBlocks = () =>
  useWrite((v: { page: string; ids: string[] }) =>
    apiFetch<{ ok: boolean }>(`${ROOT}/pages/${v.page}/blocks/reorder/`, {
      method: 'POST',
      body: { ids: v.ids },
    }),
  )

export const useUploadMedia = () =>
  useWrite((v: { file: File; alt_bn: string; alt_en: string; title: string }) => {
    const form = new FormData()
    form.set('file', v.file)
    form.set('alt_bn', v.alt_bn)
    form.set('alt_en', v.alt_en)
    form.set('title', v.title)
    return apiFetch<HomeMedia>(`${ROOT}/media/`, { method: 'POST', body: form })
  })

export const useUpdateMedia = () =>
  useWrite((v: { id: string; alt_bn?: string; alt_en?: string; title?: string }) =>
    apiFetch<HomeMedia>(`${ROOT}/media/${v.id}/`, {
      method: 'PATCH',
      body: { alt_bn: v.alt_bn, alt_en: v.alt_en, title: v.title },
    }),
  )

export const useRemoveMedia = () =>
  useWrite((id: string) => apiFetch<void>(`${ROOT}/media/${id}/`, { method: 'DELETE' }))

export const useSetSite = () =>
  useWrite((v: { logo_id: string | null; hero_id: string | null }) =>
    apiFetch(`${ROOT}/site/`, { method: 'PUT', body: v }),
  )

export type NoticeInput = Partial<
  Pick<
    HomeNotice,
    | 'on_date'
    | 'title_bn'
    | 'title_en'
    | 'media_id'
    | 'publish_from'
    | 'publish_until'
    | 'is_visible'
    | 'is_new'
  >
>

export const useCreateNotice = () =>
  useWrite((v: NoticeInput) =>
    apiFetch<HomeNotice>(`${ROOT}/notices/`, { method: 'POST', body: v }),
  )

export const useUpdateNotice = () =>
  useWrite((v: { id: string; values: NoticeInput }) =>
    apiFetch<HomeNotice>(`${ROOT}/notices/${v.id}/`, { method: 'PATCH', body: v.values }),
  )

export const useDeleteNotice = () =>
  useWrite((id: string) => apiFetch<void>(`${ROOT}/notices/${id}/`, { method: 'DELETE' }))

export const usePublish = () =>
  useWrite(
    (note: string) => apiFetch<VersionRow>(`${ROOT}/versions/`, { method: 'POST', body: { note } }),
    true,
  )

export const useRestore = () =>
  useWrite(
    (version: number) =>
      apiFetch<{ pages: number }>(`${ROOT}/restore/`, { method: 'POST', body: { version } }),
    true,
  )

/** A signed link that shows the public site with the draft (valid for a few minutes). */
export const usePreviewLink = () =>
  useMutation({
    mutationFn: () =>
      apiFetch<{ token: string; url: string }>(`${ROOT}/preview/`, { method: 'POST' }),
  })
