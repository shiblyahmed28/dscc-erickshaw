import type { Portal } from '../types'

/** `https://host/officer/applications/1` → `/applications/1` (the router's own base is the portal). */
export function toRoute(link: string, portal: Portal): string {
  try {
    const path = new URL(link, 'http://x').pathname
    return path.startsWith(`/${portal}`) ? path.slice(portal.length + 1) || '/' : path
  } catch {
    return '/'
  }
}
