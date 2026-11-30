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
