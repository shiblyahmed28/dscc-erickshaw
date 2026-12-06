import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** What the public receipt page shows (ADR-X12: the payer's name in full, and nothing else —
 * no NID, no mobile number, no address, no transaction id). */
export interface PublicReceiptSummary {
  receipt_no: string
  issued_on: string
  amount: string
  currency: string
  channel: string
  payee: string
  invoice_no: string
  status: 'VALID' | 'REVERSED'
  payer_name_bn: string
  payer_name_en: string
}

/**
 * The summary of one receipt by its token — the page a receipt's QR opens.
 *
 * No login: the endpoint is public (`GET /public/receipts/{token}/`), and the token is the
 * only thing needed. The receipt's QR and the link in the payer's SMS both point here.
 */
export function usePublicReceipt(token: string | null) {
  return useQuery({
    queryKey: ['public', 'receipt', token],
    queryFn: () => apiFetch<PublicReceiptSummary>(`/public/receipts/${token}/`),
    enabled: !!token,
    retry: false,
  })
}
