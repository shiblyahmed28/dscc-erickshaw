/** Client-side checks that mirror the server's (backend apps/core/files.py). The server still decides. */

export type FilePurpose =
  | 'PERSON_DOC'
  | 'APPLICATION_DOC'
  | 'VEHICLE_PHOTO'
  | 'EVIDENCE'
  | 'STAFF_PHOTO'
  | 'STAFF_SIGNATURE'
  | 'GENERATED_PDF'
  | 'IMPORT'
  | 'REPORT_EXPORT'
  | 'CHECKLIST_PHOTO'
  | 'COMMITTEE_FILE'
  | 'SPEEDOMETER_CERT'
  | 'OTHER'

export const MAX_UPLOAD_MB = Number(import.meta.env.VITE_FILE_MAX_MB ?? 5)

const BASE_TYPES: Record<string, string[]> = {
  'application/pdf': ['pdf'],
  'image/jpeg': ['jpg', 'jpeg'],
  'image/png': ['png'],
  'image/webp': ['webp'],
}
const IMPORT_TYPES: Record<string, string[]> = {
  'text/csv': ['csv'],
  'application/vnd.ms-excel': ['csv'],
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['xlsx'],
}

/** Purposes the server holds to narrower limits (backend apps/iam/services/profiles.py). */
const OWN_LIMITS: Partial<Record<FilePurpose, { types: string[]; kb: number }>> = {
  STAFF_SIGNATURE: { types: ['image/png'], kb: 500 },
  STAFF_PHOTO: { types: ['image/jpeg', 'image/png'], kb: 2048 },
}

/** The largest file of a purpose, in kilobytes. */
export function maxKbFor(purpose: FilePurpose): number {
  return OWN_LIMITS[purpose]?.kb ?? MAX_UPLOAD_MB * 1024
}

export type FileProblem = 'empty' | 'tooLarge' | 'type'

function extension(name: string): string {
  const dot = name.lastIndexOf('.')
  return dot < 0 ? '' : name.slice(dot + 1).toLowerCase()
}

/** Checklist photos are pictures only (X3.3); imports also take CSV and Excel. */
function typesFor(purpose: FilePurpose): Record<string, string[]> {
  if (purpose === 'IMPORT') return { ...BASE_TYPES, ...IMPORT_TYPES }
  if (purpose === 'CHECKLIST_PHOTO')
    return Object.fromEntries(Object.entries(BASE_TYPES).filter(([t]) => t.startsWith('image/')))
  const only = OWN_LIMITS[purpose]?.types
  if (only) return Object.fromEntries(Object.entries(BASE_TYPES).filter(([t]) => only.includes(t)))
  return BASE_TYPES
}

export function acceptFor(purpose: FilePurpose): string {
  const types = typesFor(purpose)
  return [
    ...new Set(
      Object.values(types)
        .flat()
        .map((e) => `.${e}`),
    ),
  ].join(',')
}

export function checkFile(
  file: Pick<File, 'name' | 'size' | 'type'>,
  purpose: FilePurpose,
  maxMb: number = maxKbFor(purpose) / 1024,
): FileProblem | null {
  if (file.size === 0) return 'empty'
  if (file.size > maxMb * 1024 * 1024) return 'tooLarge'
  const types = typesFor(purpose)
  const ext = extension(file.name)
  const typeOk = file.type === '' || file.type in types
  const extOk = Object.values(types).some((exts) => exts.includes(ext))
  return typeOk && extOk ? null : 'type'
}

export function shortHash(sha256: string): string {
  return sha256.slice(0, 8)
}
