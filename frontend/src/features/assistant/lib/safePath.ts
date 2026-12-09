/** A link from the API is a path inside the portal; anything else is dropped (no open redirect). */
export function safePath(path: string): string | null {
  return path.startsWith('/') && !path.startsWith('//') ? path : null
}
