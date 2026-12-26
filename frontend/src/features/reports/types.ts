export type DatasetColumn = {
  id: string
  label_bn: string
  label_en: string
}

export type ReportDataset = {
  id: string
  label_bn: string
  label_en: string
  columns: DatasetColumn[]
}

export type ReportDefinition = {
  id: string
  name_bn: string
  name_en: string
  dataset: string
  columns: string[]
  filters: Record<string, unknown>
  period: Record<string, unknown>
  created_by: string
  organisation: string
  is_shared: boolean
  created_at: string
}

export type ReportDefinitionInput = Pick<
  ReportDefinition,
  'name_bn' | 'name_en' | 'dataset' | 'columns' | 'filters' | 'period'
>

export type ReportRun = {
  dataset: string
  columns: string[]
  rows: Record<string, unknown>[]
  /** The preview stopped at the server's row limit; the totals still count every row. */
  truncated?: boolean
  totals: {
    row_count: number
    sums: Record<string, string | number>
  }
}

export type ReportExport = {
  id: string
  definition_id: string | null
  /** X8.1: the pre-built report this export is of (empty for a saved definition). */
  report_key: string
  format: 'XLSX' | 'CSV' | 'PDF'
  status: 'PENDING' | 'READY' | 'FAILED' | 'EXPIRED'
  expires_at: string
  error: string
  error_bn: string
  error_en: string
  created_by: string
  created_at: string
  file_id: string | null
  download_url: string | null
}

export type PayeeRevenueReport = {
  value_labels?: Record<string, string[]>
  rows: {
    payee: string
    channel: string
    gross: string
    refunded: string
    net: string
  }[]
  totals: {
    gross: string
    refunded: string
    net: string
  }
}

/** X5.5: production against quota, one row per (manufacturer, model). */
export type ManufacturerProductionRow = {
  manufacturer_id: string
  manufacturer_code: string
  manufacturer_name_bn: string
  manufacturer_name_en: string
  model_id: string
  model_name: string
  model_status: string
  licence_no: string
  licence_status: string
  valid_until: string | null
  quota_total: number | null
  quota_used: number | null
  quota_remaining: number | null
  chassis_created: number
  chassis_approved: number
  chassis_sold: number
  chassis_registered: number
  chassis_frozen: number
}

export type ManufacturerProductionReport = {
  rows: ManufacturerProductionRow[]
  totals: {
    quota_total: number
    quota_used: number
    quota_remaining: number
    chassis_created: number
    chassis_approved: number
    chassis_sold: number
    chassis_registered: number
    chassis_frozen: number
  }
}

/** X5.5: which registration number went to which chassis. */
export type ChassisRegistrationRow = {
  chassis_no: string
  manufacturer: string
  model_name: string
  approval_status: string
  status: string
  frozen: boolean
  sale_date: string | null
  buyer_nid: string
  registration_no: string
  owner_name: string
  owner_name_bn?: string
  owner_nid: string
  zone: string
  ward: string
}

export type ChassisRegistrationsReport = {
  rows: ChassisRegistrationRow[]
  totals: { row_count: number }
}

/** X8.1: the periods the backend's filter parser accepts. */
export type ReportPeriod = 'today' | '7d' | '30d' | 'month' | 'fy' | 'custom'

/** X8.1: the filters every pre-built report understands. */
export type FixedReportFilters = {
  period: ReportPeriod
  from: string
  to: string
  op_zone: string
  ward: string
  module: string
  status: string
  /** Part of a maker's name; only the reports that ask for it show the field. */
  maker?: string
}

/** X8.1: one entry of the pre-built report catalogue. */
export type FixedReportCatalogEntry = {
  key: string
  number: number
  title_bn: string
  title_en: string
  description_bn: string
  description_en: string
  permissions: string[]
  filters: string[]
  columns: string[]
  export_formats: string[]
  /** X8.1's review: the states the status filter may narrow to — so the filter bar offers a
   * list of them instead of a free-text box. */
  status_options: string[]
}

/** X8.1: the run of one pre-built report. */
export type FixedReportRun = {
  /** The server's own name of each column and total, for one the screen has no text for (I-42). */
  column_labels?: Record<string, [string, string]>
  /** The words of the codes in the rows: {code: [bn, en]} (B-042). */
  value_labels?: Record<string, [string, string]>
  key: string
  title_bn: string
  title_en: string
  columns: string[]
  rows: Record<string, unknown>[]
  totals: Record<string, string | number>
  filters: Record<string, unknown>
}
