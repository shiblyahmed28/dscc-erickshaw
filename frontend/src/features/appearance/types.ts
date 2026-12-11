import type { UiStyle } from '@/shared/style/styles'

export type TokenKind = 'colour' | 'radius' | 'font' | 'size'
export type TokenGroup = 'base' | 'brand' | 'status' | 'shape' | 'font'

/** One editable value, as `GET /core/appearance/themes/` defines it. */
export interface TokenDef {
  key: string
  kind: TokenKind
  group: TokenGroup
  label_bn: string
  label_en: string
  hint_bn: string
  hint_en: string
}

export interface FontDef {
  id: string
  label_bn: string
  label_en: string
  stack: string
}

export interface PairDef {
  id: string
  a: string
  b: string
  minimum: number
  label_bn: string
  label_en: string
}

export type TokenValues = Record<string, string | number>

export interface ContrastRow extends PairDef {
  ratio: number
  /** One of the system's own colours: shown, not held against the minimum. */
  builtin: boolean
  ok: boolean
}

export interface ThemeRow {
  id: string
  style: UiStyle
  status: 'DRAFT' | 'PUBLISHED' | 'ARCHIVED'
  version: number | null
  tokens: TokenValues
  based_on_version: number | null
  published_at: string | null
  published_by: string | null
  updated_at: string
  contrast: ContrastRow[]
}

export interface ThemesResponse {
  tokens: TokenDef[]
  fonts: FontDef[]
  pairs: PairDef[]
  radius_max: number
  base_px: Record<string, string>
  defaults: Record<UiStyle, TokenValues>
  styles: Record<UiStyle, { published: ThemeRow | null; draft: ThemeRow | null }>
}
