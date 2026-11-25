export type Channel = 'EMAIL' | 'SMS' | 'IN_APP' | 'PUSH'
export type MessageStatus = 'QUEUED' | 'SENT' | 'FAILED' | 'PENDING_DEVICE'
export type Portal = 'officer' | 'citizen'

export interface InboxItem {
  id: string
  event_code: string
  subject: string
  body: string
  link: string
  created_at: string
  read_at: string | null
}

export interface Inbox {
  unread: number
  results: InboxItem[]
}

export interface NotifyTemplate {
  id: string
  event_code: string
  channel: Channel
  subject_bn: string
  subject_en: string
  body_bn: string
  body_en: string
  is_active: boolean
  updated_at: string
}

export interface EventRule {
  id: string
  event_code: string
  audience: string
  channels: Channel[]
  is_active: boolean
}

export interface EventMeta {
  code: string
  variables: Array<{ name: string; en: string; bn: string }>
}

export interface Meta {
  events: EventMeta[]
  audiences: string[]
  audience_prefixes: string[]
  channels: Channel[]
}

export interface LogRow {
  id: string
  event_code: string
  channel: Channel
  to_address: string
  recipient_name: string
  language: 'bn' | 'en'
  subject: string
  body: string
  status: MessageStatus
  attempts: number
  next_attempt_at: string
  error: string
  sent_at: string | null
  read_at: string | null
  created_at: string
}

export interface Preview {
  ok: boolean
  subject?: string
  body?: string
  length?: number
  sms_too_long?: boolean
  problems?: Array<{ field: string; code: string; detail: string }>
}

/** The notification matrix (W2.2): events x recipient kinds, each cell a set of channels. */
export interface MatrixEvent {
  code: string
  module: string
  name_bn: string
  name_en: string
  has_context: boolean
}
export interface MatrixColumn {
  audience: string
  label: { bn: string; en: string }
}
export interface Matrix {
  channels: Channel[]
  events: MatrixEvent[]
  columns: MatrixColumn[]
  cells: Record<string, { channels: Channel[]; rule_id: string }>
  templates: string[]
  add_options: {
    roles: Array<{ code: string; name_bn: string; name_en: string }>
    organisations: Array<{ code: string; name_bn: string; name_en: string }>
  }
}

export interface SmsOutboxRow {
  id: number
  to: string
  sender: string
  text: string
  created_at: string
}
