import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import {
  type PortalChassis,
  type SaleMethod,
  type SaleResult,
  savePdf,
  useNewSaleCode,
  useRecordSale,
} from '../api/portalApi'

/**
 * Record a chassis sale, or make a new sale code (X5.4). The code is in the server's one answer:
 * it is shown here with its invoice and is gone when the dialog closes.
 */
export function SaleDialog({
  chassis,
  newCode = false,
  onClose,
}: {
  chassis: PortalChassis
  /** Only make a new code for the recorded sale. */
  newCode?: boolean
  onClose: () => void
}) {
  const { t } = useTranslation('manufacturer')
  const apiError = useApiError()
  const record = useRecordSale(chassis.id)
  const again = useNewSaleCode(chassis.id)
  const [method, setMethod] = useState<SaleMethod>('CODE')
  const [dealer, setDealer] = useState('')
  const [date, setDate] = useState('')
  const [invoice, setInvoice] = useState('')
  const [nid, setNid] = useState('')
  const [done, setDone] = useState<SaleResult | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const busy = record.isPending || again.isPending
  const ready =
    newCode ||
    (dealer.trim() !== '' &&
      date !== '' &&
      invoice.trim() !== '' &&
      (method === 'CODE' || nid.trim() !== ''))

  const submit = async () => {
    setMessage(null)
    try {
      setDone(
        newCode
          ? await again.mutateAsync()
          : await record.mutateAsync({
              method,
              dealer_name: dealer,
              sold_on: date,
              invoice_no: invoice,
              ...(method === 'NID' ? { buyer_nid: nid } : {}),
            }),
      )
    } catch (e) {
      setMessage(apiError(e))
    }
  }

  const title = newCode ? t('sale.newCode') : t('sale.record')
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>
            {title} · {chassis.chassis_no}
          </DialogTitle>
          <DialogDescription>{newCode ? t('sale.newCodeHint') : t('sale.hint')}</DialogDescription>
        </DialogHeader>
        {done ? (
          <div className="grid gap-3" role="status">
            {done.sale_code ? (
              <>
                <p className="m-0 text-sm">{t('sale.codeOnce')}</p>
                <p
                  className="m-0 rounded-xl border-2 border-ink p-3 text-center font-mono text-xl font-bold"
                  dir="ltr"
                  data-testid="sale-code"
                >
                  {done.sale_code}
                </p>
              </>
            ) : (
              <p className="m-0 text-sm">{t('sale.recordedByNid')}</p>
            )}
            <Button className="min-h-11" onClick={() => savePdf(done.invoice_pdf, done.file_name)}>
              {t('sale.download')}
            </Button>
          </div>
        ) : newCode ? null : (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t('sale.method')}>
              {(id) => (
                <select
                  id={id}
                  className={selectClass}
                  value={method}
                  onChange={(e) => setMethod(e.target.value as SaleMethod)}
                >
                  <option value="CODE">{t('sale.byCode')}</option>
                  <option value="NID">{t('sale.byNid')}</option>
                </select>
              )}
            </Field>
            {method === 'NID' ? (
              <TextField
                label={t('sale.buyerNid')}
                inputMode="numeric"
                value={nid}
                onChange={(e) => setNid(e.target.value)}
              />
            ) : null}
            <TextField
              label={t('sale.dealer')}
              value={dealer}
              onChange={(e) => setDealer(e.target.value)}
            />
            <TextField
              label={t('sale.date')}
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
            <TextField
              label={t('sale.invoiceNo')}
              value={invoice}
              onChange={(e) => setInvoice(e.target.value)}
            />
          </div>
        )}
        {message ? (
          <p role="alert" className="m-0 text-sm text-bad">
            {message}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="outline" className="min-h-11" onClick={onClose}>
            {done ? t('sale.close') : t('cancel')}
          </Button>
          {done ? null : (
            <Button className="min-h-11" disabled={!ready || busy} onClick={() => void submit()}>
              {newCode ? t('sale.makeCode') : t('save')}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
