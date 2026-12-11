import type { components } from '@/shared/api/schema'

/** One answer of ``POST /assistant/{citizen,officer}/message/`` (the schema's own type). */
export type AssistantReply = components['schemas']['Reply']
export type UnansweredReport = components['schemas']['LogReport']
export type UnansweredRow = components['schemas']['QuestionRow']
export type Portal = 'citizen' | 'officer'

export interface ChatMessage {
  id: number
  from: 'user' | 'assistant'
  text: string
  chips: string[]
  links: { label: string; path: string }[]
}

/** The longest question the API takes (``MessageInputSerializer``). */
export const MAX_MESSAGE_LENGTH = 300
