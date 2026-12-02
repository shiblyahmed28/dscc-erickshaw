import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { useApiError } from '@/shared/api/useApiError'
import { useMe } from '@/shared/auth/useMe'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/shared/components/ui/sheet'
import { formatDate, formatMoney, formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { useFeeActions, useFeeHistory, useFees } from '../api/settingsApi'
import { ChangeVersionDialog } from '../components/ChangeVersionDialog'
import { VersionList } from '../components/VersionList'
import { addDays, todayDhaka } from '../lib/dates'
import type { FeeRow, FeeVersion } from '../types'

const col = createColumns<FeeRow>()
const GROUPS: Array<[string, string[]]> = [
  ['application', ['FORM']],
  ['registration', ['REG_2P', 'REG_4P']],
  ['renewal', ['RENEW_2P', 'RENEW_4P', 'LATE_RENEWAL']],
  ['fitness', ['FITNESS']],
  ['print', ['PLATE_PRINT', 'CARD_PRINT']],
  ['change', ['OWNER_CHANGE', 'VEHICLE_CHANGE', 'DRIVER_CHANGE']],
  ['other', ['DUP_PLATE', 'DUP_BLUE_BOOK', 'TRANSFER']],
  // X3.2: the licensing modules (REVISION_X §5)
  ['manufacturer', ['MFR_APP', 'MFR_LIC', 'MFR_RENEW', 'MODEL_APP']],
  ['driving', ['DL_LEARNER', 'DL_LIC', 'DL_RENEW']],
  ['garage', ['GAR_APP', 'GAR_LIC', 'GAR_RENEW', 'CHG_LIC', 'CHG_RENEW']],
]
const AMOUNT = /^\d+(\.\d{1,2})?$/

export default function FeesPage() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const fees = useFees()
  const [selected, setSelected] = useState<string | null>(null)

  const columns = col.columns([
    col.display({
      id: 'name',
      header: t('fees.columns.code'),
      cell: ({ row }) => (
        <span>
          {pickLang(row.original as unknown as Record<string, unknown>, 'name', lang)}{' '}
          <code className="text-[12.5px] text-muted">{row.original.code}</code>
        </span>
      ),
    }),
    col.display({
      id: 'capacity',
      header: t('fees.columns.capacity'),
      cell: ({ row }) =>
        row.original.passenger_capacity
          ? t('fees.capacityValue', { count: formatNumber(row.original.passenger_capacity, lang) })
          : t('fees.none'),
    }),
    col.display({
      id: 'amount',
      header: t('fees.columns.amount'),
      cell: ({ row }) =>
        row.original.current ? formatMoney(row.original.current.amount, lang) : t('fees.none'),
    }),
    col.display({
      id: 'taxes',
      header: t('fees.columns.taxes'),
      cell: ({ row }) =>
        row.original.current
          ? [
              row.original.current.vat_applicable ? t('fees.vatShort') : null,
              row.original.current.tax_applicable ? t('fees.taxShort') : null,
            ]
              .filter(Boolean)
              .join(' · ') || t('fees.none')
          : t('fees.none'),
    }),
    col.display({
      id: 'status',
      header: t('fees.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.pending ? 'warning' : 'good'}>
          {t(row.original.pending ? 'fees.pending' : 'fees.active')}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'from',
      header: t('fees.columns.from'),
      cell: ({ row }) =>
        row.original.current
          ? formatDate(row.original.current.effective_from, lang)
          : t('fees.none'),
    }),
    col.display({
      id: 'next',
      header: t('fees.columns.next'),
      cell: ({ row }) =>
        row.original.next
          ? t('fees.scheduled', {
              date: formatDate(row.original.next.effective_from, lang),
              amount: formatMoney(row.original.next.amount, lang),
            })
          : t('fees.none'),
    }),
  ])

  if (fees.isLoading) return <LoadingState />
  if (fees.isError)
    return <ErrorState message={apiError(fees.error)} onRetry={() => void fees.refetch()} />
  const byCode = new Map((fees.data ?? []).map((f) => [f.code, f]))

  return (
    <div className="grid gap-4">
      <PageHeader title={t('fees.title')} subtitle={t('fees.subtitle')} />
      {GROUPS.map(([group, codes]) => (
        <section key={group} className="grid gap-2">
          <h3 className="m-0 text-base font-semibold">{t(`fees.groups.${group}`)}</h3>
          <DataTable
            caption={t(`fees.groups.${group}`)}
            columns={columns}
            data={codes.map((c) => byCode.get(c)).filter((f): f is FeeRow => f !== undefined)}
            getRowId={(f) => f.code}
            onRowClick={(f) => setSelected(f.code)}
          />
        </section>
      ))}
      <FeeSheet row={byCode.get(selected ?? '') ?? null} onClose={() => setSelected(null)} />
    </div>
  )
}

function FeeSheet({ row, onClose }: { row: FeeRow | null; onClose: () => void }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const me = useMe()
  const apiError = useApiError()
  const actions = useFeeActions()
  const history = useFeeHistory(row?.code ?? null)
  const [changing, setChanging] = useState(false)
  const [editing, setEditing] = useState<FeeVersion | null>(null)
  const [deleting, setDeleting] = useState<FeeVersion | null>(null)
  const [amount, setAmount] = useState('')
  const [active, setActive] = useState(true)
  const [vatOn, setVatOn] = useState(true)
  const [taxOn, setTaxOn] = useState(true)
  const code = row?.code ?? ''
  const today = todayDhaka()
  const canManage = me.data?.permissions.includes('settings.fees_manage') === true
  const valid = AMOUNT.test(amount.trim())

  const startChange = () => {
    setAmount(row?.current && !row.pending ? String(Number(row.current.amount)) : '')
    setActive(true)
    setVatOn(row?.current?.vat_applicable ?? true)
    setTaxOn(row?.current?.tax_applicable ?? true)
    setChanging(true)
  }
  const startEdit = (v: FeeVersion) => {
    setAmount(String(Number(v.amount)))
    setActive(v.is_active)
    setVatOn(v.vat_applicable)
    setTaxOn(v.tax_applicable)
    setEditing(v)
  }
  const inputs = (
    <div className="grid gap-3">
      <TextField
        label={t('fees.amount')}
        inputMode="decimal"
        value={amount}
        onChange={(e) => setAmount(e.target.value)}
      />
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />
        {t('fees.activeLabel')}
      </label>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={vatOn} onChange={(e) => setVatOn(e.target.checked)} />
        {t('fees.vatLabel')}
      </label>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={taxOn} onChange={(e) => setTaxOn(e.target.checked)} />
        {t('fees.taxLabel')}
      </label>
    </div>
  )

  return (
    <Sheet open={row !== null} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>
            {row ? pickLang(row as unknown as Record<string, unknown>, 'name', lang) : ''} · {code}
          </SheetTitle>
          <SheetDescription>
            {row?.pending ? t('fees.pendingNote') : t('fees.subtitle')}
          </SheetDescription>
        </SheetHeader>
        <div className="grid gap-4 px-4 pb-6">
          <Can perm="settings.fees_manage">
            <div>
              <Button onClick={startChange}>
                {t(row?.pending ? 'fees.activate' : 'fees.change')}
              </Button>
            </div>
          </Can>
          <h3 className="m-0 text-base font-semibold">{t('fees.history')}</h3>
          {history.isPending ? (
            <LoadingState />
          ) : history.isError ? (
            <ErrorState message={apiError(history.error)} />
          ) : (
            <VersionList
              versions={history.data ?? []}
              labels={{ editFuture: 'fees.editFuture', deleteFuture: 'fees.deleteFuture' }}
              render={(v) =>
                `${formatMoney(v.amount, lang)}${v.is_active ? '' : ` · ${t('fees.notActive')}`}`
              }
              onEdit={canManage ? startEdit : undefined}
              onDelete={canManage ? setDeleting : undefined}
            />
          )}
        </div>
        <ChangeVersionDialog
          open={changing}
          title={t('fees.changeTitle', { code })}
          isSuperAdmin={me.data?.is_super_admin === true}
          valueValid={valid}
          preview={async (i) =>
            (
              await actions.change(
                code,
                {
                  ...i,
                  amount: amount.trim(),
                  is_active: active,
                  vat_applicable: vatOn,
                  tax_applicable: taxOn,
                },
                true,
              )
            ).plan
          }
          submit={(i) =>
            actions.change(
              code,
              {
                ...i,
                amount: amount.trim(),
                is_active: active,
                vat_applicable: vatOn,
                tax_applicable: taxOn,
              },
              false,
            )
          }
          successMessage={t('fees.saved')}
          onClose={() => setChanging(false)}
        >
          {inputs}
        </ChangeVersionDialog>
        <ChangeVersionDialog
          open={editing !== null}
          title={t('fees.editTitle')}
          initialDate={editing?.effective_from ?? addDays(today, 1)}
          minDate={addDays(today, 1)}
          isSuperAdmin={false}
          valueValid={valid}
          preview={async (i) =>
            (
              await actions.edit(
                editing?.id ?? '',
                {
                  ...i,
                  amount: amount.trim(),
                  is_active: active,
                  vat_applicable: vatOn,
                  tax_applicable: taxOn,
                },
                true,
              )
            ).plan
          }
          submit={(i) =>
            actions.edit(
              editing?.id ?? '',
              {
                ...i,
                amount: amount.trim(),
                is_active: active,
                vat_applicable: vatOn,
                tax_applicable: taxOn,
              },
              false,
            )
          }
          successMessage={t('fees.saved')}
          onClose={() => setEditing(null)}
        >
          {inputs}
        </ChangeVersionDialog>
        <ConfirmDialog
          open={deleting !== null}
          title={t('fees.deleteTitle')}
          description={t('fees.deleteBody')}
          requireReason
          destructive
          confirmLabel={t('fees.deleteFuture')}
          onCancel={() => setDeleting(null)}
          onConfirm={(reason) => {
            const target = deleting
            setDeleting(null)
            if (target)
              void actions
                .remove(target.id, reason, false)
                .then(() => toast.success(t('fees.deleted')))
                .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      </SheetContent>
    </Sheet>
  )
}
