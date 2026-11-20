import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { DataTable } from './DataTable'
import { createColumns } from './dataTableColumns'

interface Row {
  id: string
  name: string
}
const col = createColumns<Row>()
const columns = col.columns([
  col.display({ id: 'id', header: 'আইডি', cell: ({ row }) => row.original.id }),
  col.display({ id: 'name', header: 'নাম', cell: ({ row }) => row.original.name }),
])
const rows: Row[] = [
  { id: 'a', name: 'রহিম' },
  { id: 'b', name: 'করিম' },
]

const base = { columns, getRowId: (r: Row) => r.id, caption: 'তালিকা' }

describe('DataTable', () => {
  it('renders headers and rows inside an accessible table', () => {
    renderWithProviders(<DataTable {...base} data={rows} />)
    const table = screen.getByRole('table', { name: 'তালিকা' })
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual(['আইডি', 'নাম'])
    expect(within(table).getAllByRole('row')).toHaveLength(3) // header + 2
    expect(within(table).getByText('করিম')).toBeInTheDocument()
  })

  it('shows loading and empty states', () => {
    const { rerender } = renderWithProviders(<DataTable {...base} data={[]} isLoading />)
    expect(screen.getByRole('status')).toBeInTheDocument()
    rerender(<DataTable {...base} data={[]} emptyTitle="কিছু নেই" />)
    expect(screen.getByText('কিছু নেই')).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('calls onRowClick with the row data', async () => {
    const onRowClick = vi.fn()
    renderWithProviders(<DataTable {...base} data={rows} onRowClick={onRowClick} />)
    await userEvent.click(screen.getByText('রহিম'))
    expect(onRowClick).toHaveBeenCalledWith(rows[0])
  })

  it('pages through a server-paged list with Bangla digits', async () => {
    const onPageChange = vi.fn()
    renderWithProviders(
      <DataTable
        {...base}
        data={rows}
        page={2}
        pageSize={25}
        total={60}
        onPageChange={onPageChange}
      />,
    )
    expect(screen.getByText('পাতা ২ / ৩')).toBeInTheDocument()
    expect(screen.getByText('মোট ৬০টি')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'পরের' }))
    expect(onPageChange).toHaveBeenLastCalledWith(3)
    await userEvent.click(screen.getByRole('button', { name: 'আগের' }))
    expect(onPageChange).toHaveBeenLastCalledWith(1)
  })

  it('disables previous on the first page and next on the last', () => {
    const { rerender } = renderWithProviders(
      <DataTable {...base} data={rows} page={1} total={30} onPageChange={() => {}} />,
    )
    expect(screen.getByRole('button', { name: 'আগের' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'পরের' })).toBeEnabled()
    rerender(<DataTable {...base} data={rows} page={2} total={30} onPageChange={() => {}} />)
    expect(screen.getByRole('button', { name: 'পরের' })).toBeDisabled()
  })
})
