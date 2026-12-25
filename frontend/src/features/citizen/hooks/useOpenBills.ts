import { useCitizenDues } from '@/features/finance/api/financeApi'
import type { Invoice } from '@/features/finance/types'
import { useMyActions } from '../api/citizenApi'

export type OpenBill = Pick<Invoice, 'id' | 'kind' | 'balance' | 'due_date'>

/** Unpaid bills no application on the to-do card already asks for (X11, I-38): a traffic fine and
 * a yearly renewal have no application, so the card said that nothing was waiting. */
export function useOpenBills(): OpenBill[] {
  const actions = useMyActions()
  const dues = useCitizenDues()
  const asked = new Set((actions.data ?? []).map((a) => a.next_step.button?.target))
  return (dues.data?.items ?? []).filter(
    (i) =>
      (i.status === 'UNPAID' || i.status === 'PARTIAL') &&
      !i.slip_pending &&
      !asked.has(`/dues/${i.id}/pay`),
  )
}
