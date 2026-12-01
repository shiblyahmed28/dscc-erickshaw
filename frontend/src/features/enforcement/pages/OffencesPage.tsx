import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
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
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TextField } from '@/features/iam/components/fields'
import { ChangeVersionDialog } from '@/features/settings/components/ChangeVersionDialog'
import { type OffenceRow, useOffenceActions, useOffenceAdmin } from '../api/enforcementApi'

const col = createColumns<OffenceRow>()
const AMOUNT = /^\d+(\.\d{1,2})?$/
const CODE = /^[A-Za-z0-9_-]{1,20}$/

/**
 * Police settings: Rule 19 offences and their fines (X1.3). A fine changes from a date; cases
 * filed before keep their own amount. Only the police administrator reaches this page.
 */
export default function OffencesPage() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const rows = useOffenceAdmin()
  const actions = useOffenceActions()
  const me = useMe()
  const [changing, setChanging] = useState<OffenceRow | null>(null)
  const [toggling, setToggling] = useState<OffenceRow | null>(null)
  const [adding, setAdding] = useState(false)

  const money = (v: string | null | undefined) => (v ? formatMoney(v, lang) : t('offences.none'))
  const columns = col.columns([
    col.display({
      id: 'name',
      header: t('offences.columns.offence'),
      cell: ({ row }) => (
        <span>
          {lang === 'bn' ? row.original.title_bn : row.original.title_en}
          <span className="block text-xs text-muted">
            {row.original.offence_code}
            {row.original.rule_ref ? ` · ${row.original.rule_ref}` : ''}
          </span>
        </span>
      ),
    }),
    col.display({
      id: 'fine',
      header: t('offences.columns.fine'),
      cell: ({ row }) => money(row.original.fine_amount),
    }),
    col.display({
      id: 'repeat',
      header: t('offences.columns.repeat'),
      cell: ({ row }) => money(row.original.repeat_amount),
    }),
    col.display({
      id: 'vat',
      header: t('offences.columns.vat'),
      cell: ({ row }) =>
        row.original.current?.vat_applicable ? t('offences.vatOn') : t('offences.vatOff'),
    }),
    col.display({
      id: 'next',
      header: t('offences.columns.next'),
      cell: ({ row }) =>
        row.original.upcoming
          ? t('offences.scheduled', {
              date: formatDate(row.original.upcoming.effective_from, lang),
              amount: formatMoney(row.original.upcoming.fine_amount, lang),
            })
          : t('offences.none'),
    }),
    col.display({
      id: 'status',
      header: t('offences.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.is_active ? 'good' : 'neutral'}>
          {t(row.original.is_active ? 'offences.active' : 'offences.inactive')}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'actions',
      header: t('offences.columns.actions'),
      cell: ({ row }) => (
        <span className="flex flex-wrap gap-2">
          <Button variant="outline" className="min-h-11" onClick={() => setChanging(row.original)}>
            {t('offences.changeFine')}
          </Button>
          <Button variant="outline" className="min-h-11" onClick={() => setToggling(row.original)}>
            {t(row.original.is_active ? 'offences.deactivate' : 'offences.activate')}
          </Button>
        </span>
      ),
    }),
  ])

  if (rows.isLoading) return <LoadingState />
  if (rows.isError)
    return <ErrorState message={apiError(rows.error)} onRetry={() => void rows.refetch()} />

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader title={t('offences.title')} subtitle={t('offences.subtitle')} />
        <Button className="min-h-11" onClick={() => setAdding(true)}>
          {t('offences.add')}
        </Button>
      </div>
      <DataTable
        caption={t('offences.title')}
        columns={columns}
        data={rows.data ?? []}
        getRowId={(r) => r.id}
      />
      {changing ? (
        <FineDialog
          row={changing}
          isSuperAdmin={me.data?.is_super_admin === true}
          changeFine={actions.changeFine}
          onClose={() => setChanging(null)}
        />
      ) : null}
      <ConfirmDialog
        open={toggling !== null}
        title={toggling ? t(toggling.is_active ? 'offences.deactivate' : 'offences.activate') : ''}
        description={toggling ? t('offences.toggleHelp') : ''}
        onCancel={() => setToggling(null)}
        onConfirm={() => {
          if (toggling)
            actions.setActive.mutate(
              { id: toggling.id, active: !toggling.is_active },
              { onError: (e) => toast.error(apiError(e)) },
            )
          setToggling(null)
        }}
      />
      {adding ? <AddDialog onClose={() => setAdding(false)} /> : null}
    </div>
  )
}

function FineDialog({
  row,
  isSuperAdmin,
  changeFine,
  onClose,
}: {
  row: OffenceRow
  isSuperAdmin: boolean
  changeFine: ReturnType<typeof useOffenceActions>['changeFine']
  onClose: () => void
}) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const [fine, setFine] = useState(row.fine_amount ?? '')
  // a repeat fine equal to the fine follows it (sent empty): otherwise raising the fine alone
  // would leave repeat offenders paying less than a first offender (audit X1)
  const [repeat, setRepeat] = useState(
    row.repeat_amount && row.repeat_amount !== row.fine_amount ? row.repeat_amount : '',
  )
  const [vat, setVat] = useState(row.current?.vat_applicable ?? false)
  const valid = AMOUNT.test(fine.trim()) && (repeat.trim() === '' || AMOUNT.test(repeat.trim()))
  const body = (i: { effective_from: string; reason: string }) => ({
    fine_amount: fine.trim(),
    repeat_amount: repeat.trim(),
    vat_applicable: vat,
    effective_from: i.effective_from,
    reason: i.reason,
  })
  return (
    <ChangeVersionDialog
      open
      title={t('offences.changeTitle', {
        name: lang === 'bn' ? row.title_bn : row.title_en,
      })}
      description={t('offences.changeHelp')}
      isSuperAdmin={isSuperAdmin}
      valueValid={valid}
      withReference={false}
      preview={async (i) => (await changeFine(row.id, body(i), true)).plan}
      submit={(i) => changeFine(row.id, body(i), false)}
      successMessage={t('offences.changed')}
      onClose={onClose}
    >
      <TextField
        label={t('offences.fineLabel')}
        inputMode="decimal"
        value={fine}
        onChange={(e) => setFine(e.target.value)}
      />
      <TextField
        label={t('offences.repeatLabel')}
        hint={t('offences.repeatHint')}
        inputMode="decimal"
        value={repeat}
        onChange={(e) => setRepeat(e.target.value)}
      />
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" checked={vat} onChange={(e) => setVat(e.target.checked)} />
        {t('offences.vatLabel')}
      </label>
    </ChangeVersionDialog>
  )
}

function AddDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation('settings')
  const { t: tc } = useTranslation('common')
  const apiError = useApiError()
  const { create } = useOffenceActions()
  const [v, setV] = useState({
    offence_code: '',
    title_bn: '',
    title_en: '',
    fine_amount: '',
    repeat_amount: '',
  })
  const [message, setMessage] = useState<string | null>(null)
  const valid =
    CODE.test(v.offence_code.trim()) &&
    v.title_bn.trim() !== '' &&
    v.title_en.trim() !== '' &&
    AMOUNT.test(v.fine_amount.trim()) &&
    (v.repeat_amount.trim() === '' || AMOUNT.test(v.repeat_amount.trim()))
  const set = (key: keyof typeof v) => (e: { target: { value: string } }) =>
    setV({ ...v, [key]: e.target.value })
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t('offences.add')}</DialogTitle>
          <DialogDescription>{t('offences.addHelp')}</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3">
          <TextField
            label={t('offences.codeLabel')}
            value={v.offence_code}
            onChange={set('offence_code')}
          />
          <TextField label={t('offences.titleBn')} value={v.title_bn} onChange={set('title_bn')} />
          <TextField label={t('offences.titleEn')} value={v.title_en} onChange={set('title_en')} />
          <TextField
            label={t('offences.fineLabel')}
            inputMode="decimal"
            value={v.fine_amount}
            onChange={set('fine_amount')}
          />
          <TextField
            label={t('offences.repeatLabel')}
            hint={t('offences.repeatHint')}
            inputMode="decimal"
            value={v.repeat_amount}
            onChange={set('repeat_amount')}
          />
          {message ? (
            <p role="alert" className="m-0 text-[12.5px] text-bad">
              {message}
            </p>
          ) : null}
        </div>
        <DialogFooter>
          <Button variant="outline" className="min-h-11" onClick={onClose}>
            {tc('action.cancel')}
          </Button>
          <Button
            className="min-h-11"
            disabled={!valid || create.isPending}
            onClick={() =>
              create.mutate(
                {
                  offence_code: v.offence_code.trim(),
                  title_bn: v.title_bn.trim(),
                  title_en: v.title_en.trim(),
                  fine_amount: v.fine_amount.trim(),
                  repeat_amount: v.repeat_amount.trim(),
                },
                {
                  onSuccess: () => {
                    toast.success(t('offences.added'))
                    onClose()
                  },
                  onError: (e) => setMessage(apiError(e)),
                },
              )
            }
          >
            {t('offences.save')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
