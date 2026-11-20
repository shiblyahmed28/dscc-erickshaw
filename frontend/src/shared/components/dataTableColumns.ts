import { createColumnHelper, tableFeatures, type RowData } from '@tanstack/react-table'

// Core-only table: sorting, filtering and paging are done by the server (docs/API.md), so no row-model
// features are needed. Later modules can add features (column chooser, export) here.
export const dataTableFeatures = tableFeatures({})
export type DataTableFeatures = typeof dataTableFeatures

/** `createColumns<Row>().columns([ col.display({...}), col.accessor('field', {...}) ])`. */
export function createColumns<T extends RowData>() {
  return createColumnHelper<DataTableFeatures, T>()
}
