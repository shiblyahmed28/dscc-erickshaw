import type { Lang } from './format'

/** One row an import refuses: the notes in English and, from the server, in Bangla (B-108). */
export interface RowProblems {
  row: number
  problems: string[]
  problems_bn?: string[]
}

export function rowProblemText(row: RowProblems, lang: Lang): string {
  return ((lang === 'bn' && row.problems_bn) || row.problems).join('; ')
}
