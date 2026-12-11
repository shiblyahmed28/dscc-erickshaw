import { useMutation, useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Lang } from '@/shared/i18n/format'
import type { AssistantReply, Portal, UnansweredReport } from '../types'

/** Ask one question of the portal's own assistant: the citizen's and the officer's are separate
 * endpoints. The language is the one on the screen: the user's choice wins over the script of the
 * words they type. Nothing is kept on the page between visits. */
export function useAsk(portal: Portal) {
  return useMutation({
    mutationFn: ({ message, lang }: { message: string; lang: Lang }) =>
      apiFetch<AssistantReply>(`/assistant/${portal}/message/`, {
        method: 'POST',
        body: { message, lang },
      }),
  })
}

/** The administrators' report of questions the assistant could not answer (`assistant.view_log`). */
export function useUnanswered() {
  return useQuery({
    queryKey: ['assistant', 'unanswered'],
    queryFn: () => apiFetch<UnansweredReport>('/assistant/unanswered/'),
  })
}
