import { apiUrl } from '@/shared/api/client'
import type { BlockData } from './types'

export function str(data: BlockData, key: string): string {
  const v = data[key]
  return typeof v === 'string' ? v : ''
}

export function list(data: BlockData, key: string): Record<string, unknown>[] {
  const v = data[key]
  return Array.isArray(v) ? (v as Record<string, unknown>[]) : []
}

/** A media file as the browser can load it (the draft needs the preview token). */
export const mediaUrl = (id: string, token: string) =>
  apiUrl(`/public/homepage/media/${id}/${token ? `?preview=${encodeURIComponent(token)}` : ''}`)
