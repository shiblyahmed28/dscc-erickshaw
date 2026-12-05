export type Channel = 'EMAIL' | 'SMS' | 'IN_APP' | 'PUSH'
export type MessageStatus = 'QUEUED' | 'SENT' | 'FAILED' | 'PENDING_DEVICE'
export type Portal = 'officer' | 'citizen'

/** The server's paged answer (docs/API.md). */
export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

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

/** The state of one text message in the outbox (X8.2). The four failure states say *why* it did
 * not go out: wait, fix the number, or fix the gateway. */
export type SmsLogStatus = 'PENDING' | 'SENT' | 'FAILED' | 'FAILED_PERMANENT' | 'FAILED_PROVIDER'

/** One row of the SMS log (X8.2). The phone is in full (ADR-X01: no masking on officer screens);
 * the text of a one-time code arrives already hidden ("OTP (hidden)"). */
export interface SmsLogRow {
  id: number
  event_code: string
  purpose: string
  to_number: string
  sender: string
  text: string
  is_otp: boolean
  status: SmsLogStatus
  attempts: number
  provider_response: string
  error: string
  next_attempt_at: string | null
  sent_at: string | null
  created_at: string
}

export interface SmsLogFilters {
  event_code: string
  status: string
  purpose: string
  recipient: string
  otp: string
}

export const EMPTY_SMS_LOG_FILTERS: SmsLogFilters = {
  event_code: '',
  status: '',
  purpose: '',
  recipient: '',
  otp: '',
}

export const SMS_LOG_PAGE_SIZE = 25
