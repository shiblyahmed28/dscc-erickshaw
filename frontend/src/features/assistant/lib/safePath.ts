/** A link from the API is a path inside the portal; anything else is dropped (no open redirect). */
export function safePath(path: string): string | null {
  return path.startsWith('/') && !path.startsWith('//') ? path : null
}

/** A path under `/pages/` is a page of the public homepage (for example the contact page): it is a
 * full page load, not a route of this app, and it sits under the deployment prefix. */
export const isSitePage = (path: string): boolean => path.startsWith('/pages/')

const BASE_PREFIX = (import.meta.env.VITE_BASE_PATH ?? '').replace(/\/+$/, '')
export const sitePageHref = (path: string): string => `${BASE_PREFIX}${path}`
