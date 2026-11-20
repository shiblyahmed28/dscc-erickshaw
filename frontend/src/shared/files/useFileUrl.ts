import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

export interface FileUrl {
  url: string
  expires_at: string
}

/**
 * Presigned download link for a stored file (valid 5 minutes). Fetched on demand: pass
 * `enabled: true` when the user asks for the link so a stale link is never shown.
 */
export function useFileUrl(id: string | undefined, opts: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: ['files', id, 'url'],
    queryFn: () => apiFetch<FileUrl>(`/core/files/${id}/url/`),
    enabled: Boolean(id) && (opts.enabled ?? true),
    // links expire after 5 minutes: never reuse one older than 4
    staleTime: 4 * 60_000,
    gcTime: 4 * 60_000,
  })
}
