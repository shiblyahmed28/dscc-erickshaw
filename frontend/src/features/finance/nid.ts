/** A NID has 10, 13 or 17 digits: such a search goes in a POST body, never in a URL. */
export function looksLikeNid(term: string): boolean {
  const digits = term.replace(/[\s-]/g, '')
  return /^\d+$/.test(digits) && [10, 13, 17].includes(digits.length)
}
