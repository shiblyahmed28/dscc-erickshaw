import type { ColumnDef, RowData } from '@tanstack/react-table'
import { useState } from 'react'
import type { DataTableFeatures } from '@/shared/components/dataTableColumns'

/** The columns a user hid on one register, kept in this browser (not on the account). */
export function useHiddenColumns(key: string): [string[], (hidden: string[]) => void] {
  const storage = `dscc.poth.columns.${key}`
  const [hidden, set] = useState<string[]>(() => {
    try {
      const v: unknown = JSON.parse(localStorage.getItem(storage) ?? '[]')
      return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : []
    } catch {
      return []
    }
  })
  return [
    hidden,
    (next) => {
      set(next)
      try {
        localStorage.setItem(storage, JSON.stringify(next))
      } catch {
        // a full or blocked store only means the choice is not kept
      }
    },
  ]
}

/** The choices of the column chooser: each column's id and its header text. */
export function columnChoices<T extends RowData>(
  columns: ColumnDef<DataTableFeatures, T>[],
): { id: string; label: string }[] {
  return columns.map((c) => ({
    id: String(c.id),
    label: typeof c.header === 'string' ? c.header : String(c.id),
  }))
}
