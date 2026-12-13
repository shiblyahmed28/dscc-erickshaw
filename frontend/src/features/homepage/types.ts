/** The officer API of Homepage management (X10.8, `docs/API.md` `homepage`). */

export type BlockType =
  | 'TEXT'
  | 'STEPS'
  | 'CHECKLIST'
  | 'FEE_TABLE'
  | 'PICTURE_GUIDE'
  | 'FAQ'
  | 'NOTICES'
  | 'CONTACT'
  | 'CTA'
  | 'HERO'
  | 'SERVICE_CARDS'
  | 'STATUS_CHECK'
  | 'HELP_BAND'

export type PageKind = 'HOME' | 'SERVICE' | 'PAGE'
export type MenuPlace = 'TOP' | 'FOOTER' | 'BOTH' | 'NONE'

/** A block's content: bilingual `*_bn` / `*_en` pairs and lists; validated on the server. */
export type BlockData = Record<string, unknown>

export interface HomeBlock {
  id: string
  page: string
  type: BlockType
  data: BlockData
  position: number
  is_visible: boolean
}

export interface HomePage {
  id: string
  slug: string
  kind: PageKind
  title_bn: string
  title_en: string
  summary_bn: string
  summary_en: string
  colour: string
  icon: string
  menu: MenuPlace
  position: number
  is_visible: boolean
  apply_path: string
  blocks: HomeBlock[]
}

export interface HomeMedia {
  id: string
  kind: 'IMAGE' | 'DOCUMENT'
  title: string
  alt_bn: string
  alt_en: string
  mime: string
  size_bytes: number
  is_active: boolean
  created_at: string
}

export interface HomeNotice {
  id: string
  on_date: string
  title_bn: string
  title_en: string
  media_id: string | null
  publish_from: string | null
  publish_until: string | null
  is_visible: boolean
  is_new: boolean
}

export interface FeeOption {
  code: string
  name_bn: string
  name_en: string
  amount: string | null
}

export interface Options {
  block_types: BlockType[]
  colours: string[]
  icons: string[]
  actors: string[]
  screens: string[]
  menus: MenuPlace[]
  fee_codes: FeeOption[]
}

export interface Overview {
  pages: HomePage[]
  site: { logo_id: string | null; hero_id: string | null }
  notices: HomeNotice[]
  media: HomeMedia[]
  live_version: number | null
  has_changes: boolean
  options: Options
}

export interface VersionRow {
  version: number
  note: string
  published_at: string
  published_by: string | null
  pages: number
}
