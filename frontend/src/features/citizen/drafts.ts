/** A form still being filled in. A submitted service request waiting for its fee is also DRAFT,
 * but it is not "buy the form" or "continue". */
export function isEditableDraft(a: { state: string; submitted_at?: string | null }): boolean {
  return (a.state === 'DRAFT' || a.state === 'FORM_BOUGHT') && !a.submitted_at
}
