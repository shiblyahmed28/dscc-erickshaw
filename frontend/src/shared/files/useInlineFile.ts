import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

export interface InlineFile {
  url: string
  expires_at: string
  mime_type: string
  name: string
}

/** Short-lived (5 min) signed link that shows the file inline, with its type and name. Never
 * cached beyond 4 minutes; the server decides who may open it (404 otherwise). */
export function useInlineFile(fileId: string | null | undefined) {
  return useQuery({
    queryKey: ['files', fileId, 'inline'],
    queryFn: () => apiFetch<InlineFile>(`/core/files/${fileId}/url/?inline=1`),
    enabled: Boolean(fileId),
    staleTime: 4 * 60_000,
    gcTime: 4 * 60_000,
    retry: false,
  })
}
