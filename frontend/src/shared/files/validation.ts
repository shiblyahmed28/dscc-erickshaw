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

export type FileProblem = 'empty' | 'tooLarge' | 'type'

function extension(name: string): string {
  const dot = name.lastIndexOf('.')
  return dot < 0 ? '' : name.slice(dot + 1).toLowerCase()
}

export function acceptFor(purpose: FilePurpose): string {
  const types = purpose === 'IMPORT' ? { ...BASE_TYPES, ...IMPORT_TYPES } : BASE_TYPES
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
  maxMb: number = MAX_UPLOAD_MB,
): FileProblem | null {
  if (file.size === 0) return 'empty'
  if (file.size > maxMb * 1024 * 1024) return 'tooLarge'
  const types = purpose === 'IMPORT' ? { ...BASE_TYPES, ...IMPORT_TYPES } : BASE_TYPES
  const ext = extension(file.name)
  const typeOk = file.type === '' || file.type in types
  const extOk = Object.values(types).some((exts) => exts.includes(ext))
  return typeOk && extOk ? null : 'type'
}

export function shortHash(sha256: string): string {
  return sha256.slice(0, 8)
}
