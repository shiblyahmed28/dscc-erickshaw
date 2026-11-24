import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import {
  type MushakSettings,
  useMushakSettings,
  useSaveMushakSettings,
} from '@/features/finance/api/financeApi'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { Button } from '@/shared/components/ui/button'

/** Settings → VAT and Tax: the DSCC BIN and supplier details printed on every Mushak-6.3. */
export function MushakSettingsCard() {
  const q = useMushakSettings()
  return q.data ? <Form key={q.dataUpdatedAt} initial={q.data} /> : null
}

function Form({ initial }: { initial: MushakSettings }) {
  const { t } = useTranslation('settings')
  const apiError = useApiError()
  const save = useSaveMushakSettings()
  const [f, setF] = useState({
    bin: initial.bin,
    supplier_name_bn: initial.supplier_name_bn,
    supplier_name_en: initial.supplier_name_en,
    supplier_address_bn: initial.supplier_address_bn,
    supplier_address_en: initial.supplier_address_en,
  })
  const field = (key: keyof typeof f, label: string) => (
    <TextField
      label={label}
      value={f[key]}
      onChange={(e) => setF((x) => ({ ...x, [key]: e.target.value }))}
    />
  )
  return (
    <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4">
      <h2 className="m-0 text-lg">{t('mushak.title')}</h2>
      <p className="m-0 text-sm text-muted">{t('mushak.hint')}</p>
      {initial.bin_pending ? (
        <p role="status" className="m-0 text-sm text-warn">
          {t('mushak.pending')}
        </p>
      ) : null}
      <div className="grid gap-2 md:grid-cols-2">
        {field('bin', t('mushak.bin'))}
        {field('supplier_name_bn', t('mushak.nameBn'))}
        {field('supplier_name_en', t('mushak.nameEn'))}
        {field('supplier_address_bn', t('mushak.addressBn'))}
        {field('supplier_address_en', t('mushak.addressEn'))}
      </div>
      <Can perm="finance.tax_manage">
        <div>
          <Button
            disabled={save.isPending}
            onClick={() =>
              save
                .mutateAsync(f)
                .then(() => toast.success(t('mushak.saved')))
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('mushak.save')}
          </Button>
        </div>
      </Can>
    </section>
  )
}
