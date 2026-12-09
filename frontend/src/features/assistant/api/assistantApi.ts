import { useMutation } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Lang } from '@/shared/i18n/format'
import type { AssistantReply } from '../types'

/** Ask one question. The language is the one on the screen: the user's choice wins over the
 * script of the words they type. Nothing is kept on the page between visits. */
export function useAsk() {
  return useMutation({
    mutationFn: ({ message, lang }: { message: string; lang: Lang }) =>
      apiFetch<AssistantReply>('/assistant/message/', {
        method: 'POST',
        body: { message, lang },
      }),
  })
}
