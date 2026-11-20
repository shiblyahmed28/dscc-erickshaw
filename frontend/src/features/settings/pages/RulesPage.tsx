import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Can } from '@/shared/auth/Can'
import { useMe } from '@/shared/auth/useMe'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/shared/components/ui/sheet'
import { formatDate, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { toast } from 'sonner'
import { useRuleActions, useRuleHistory, useRules } from '../api/settingsApi'
import { ChangeVersionDialog } from '../components/ChangeVersionDialog'
import { NidLimitCard } from '../components/NidLimitCard'
import { RuleValueInput } from '../components/RuleValueInput'
import { VersionList } from '../components/VersionList'
import { addDays, todayDhaka } from '../lib/dates'
import { defaultFor, formatRuleValue } from '../lib/ruleValue'
import type { RuleRow, RuleVersion } from '../types'

const col = createColumns<RuleRow>()

export default function RulesPage() {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const rules = useRules()
  const [selected, setSelected] = useState<string | null>(null)

  const columns = col.columns([
    col.display({
      id: 'code',
      header: t('rules.columns.code'),
      cell: ({ row }) => <code className="text-[12.5px]">{row.original.code}</code>,
    }),
    col.display({
      id: 'description',
      header: t('rules.columns.description'),
      cell: ({ row }) =>
        pickLang(row.original as unknown as Record<string, unknown>, 'description', lang) ||
        t('rules.noDescription'),
    }),
    col.display({
      id: 'value',
      header: t('rules.columns.value'),
      cell: ({ row }) =>
        row.original.current
          ? formatRuleValue(row.original.code, row.original.current.value, lang, t)
          : '—',
    }),
    col.display({
      id: 'from',
      header: t('rules.columns.from'),
      cell: ({ row }) =>
        row.original.current ? formatDate(row.original.current.effective_from, lang) : '—',
    }),
    col.display({
      id: 'reference',
      header: t('rules.columns.reference'),
      cell: ({ row }) => row.original.current?.gazette_ref || '—',
    }),
    col.display({
      id: 'next',
      header: t('rules.columns.next'),
      cell: ({ row }) =>
        row.original.next
          ? t('rules.scheduled', {
              date: formatDate(row.original.next.effective_from, lang),
              value: formatRuleValue(row.original.code, row.original.next.value, lang, t),
            })
          : '—',
    }),
  ])

  return (
    <div className="grid gap-4">
      <PageHeader title={t('rules.title')} subtitle={t('rules.subtitle')} />
      <NidLimitCard />
      {rules.isError ? (
        <ErrorState message={apiError(rules.error)} onRetry={() => void rules.refetch()} />
      ) : (
        <DataTable
          caption={t('rules.title')}
          columns={columns}
          data={rules.data ?? []}
          getRowId={(r) => r.code}
          isLoading={rules.isLoading}
          onRowClick={(r) => setSelected(r.code)}
        />
      )}
      <RuleSheet
        row={rules.data?.find((r) => r.code === selected) ?? null}
        onClose={() => setSelected(null)}
      />
    </div>
  )
}

function RuleSheet({ row, onClose }: { row: RuleRow | null; onClose: () => void }) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const me = useMe()
  const actions = useRuleActions()
  const history = useRuleHistory(row?.code ?? null)
  const [changing, setChanging] = useState(false)
  const [editing, setEditing] = useState<RuleVersion | null>(null)
  const [deleting, setDeleting] = useState<RuleVersion | null>(null)
  const [value, setValue] = useState<unknown>(undefined)
  const apiError = useApiError()
  const isSuper = me.data?.is_super_admin === true
  const code = row?.code ?? ''
  const today = todayDhaka()
  const valueValid =
    value !== undefined && value !== null && !(typeof value === 'number' && Number.isNaN(value))

  const startChange = () => {
    setValue(row?.current?.value ?? (row ? defaultFor(row.schema) : undefined))
    setChanging(true)
  }
  const startEdit = (v: RuleVersion) => {
    setValue(v.value)
    setEditing(v)
  }

  return (
    <Sheet open={row !== null} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{code}</SheetTitle>
          <SheetDescription>
            {row ? pickLang(row as unknown as Record<string, unknown>, 'description', lang) : ''}
          </SheetDescription>
        </SheetHeader>
        <div className="grid gap-4 px-4 pb-6">
          <Can perm="settings.rules_manage">
            <div>
              <Button onClick={startChange}>{t('rules.change')}</Button>
            </div>
          </Can>
          <h3 className="m-0 text-base font-semibold">{t('rules.history')}</h3>
          {history.isPending ? (
            <LoadingState />
          ) : history.isError ? (
            <ErrorState message={apiError(history.error)} />
          ) : (
            <VersionList
              versions={history.data ?? []}
              labels={{ editFuture: 'rules.editFuture', deleteFuture: 'rules.deleteFuture' }}
              render={(v) => formatRuleValue(code, v.value, lang, t)}
              onEdit={
                me.data?.permissions.includes('settings.rules_manage') ? startEdit : undefined
              }
              onDelete={
                me.data?.permissions.includes('settings.rules_manage') ? setDeleting : undefined
              }
            />
          )}
        </div>

        {row ? (
          <>
            <ChangeVersionDialog
              open={changing}
              title={t('rules.changeTitle', { code })}
              isSuperAdmin={isSuper}
              valueValid={valueValid}
              preview={async (i) => (await actions.change(code, { ...i, value }, true)).plan}
              submit={(i) => actions.change(code, { ...i, value }, false)}
              successMessage={t('rules.saved')}
              onClose={() => setChanging(false)}
            >
              <RuleValueInput
                schema={row.schema}
                value={value}
                onChange={setValue}
                label={t('rules.valueLabel')}
              />
            </ChangeVersionDialog>
            <ChangeVersionDialog
              open={editing !== null}
              title={t('rules.editTitle')}
              initialDate={editing?.effective_from ?? addDays(today, 1)}
              minDate={addDays(today, 1)}
              isSuperAdmin={false}
              valueValid={valueValid}
              preview={async (i) =>
                (await actions.edit(editing?.id ?? '', { ...i, value }, true)).plan
              }
              submit={(i) => actions.edit(editing?.id ?? '', { ...i, value }, false)}
              successMessage={t('rules.saved')}
              onClose={() => setEditing(null)}
            >
              <RuleValueInput
                schema={row.schema}
                value={value}
                onChange={setValue}
                label={t('rules.valueLabel')}
              />
            </ChangeVersionDialog>
          </>
        ) : null}
        <ConfirmDialog
          open={deleting !== null}
          title={t('rules.deleteTitle')}
          description={t('rules.deleteBody')}
          requireReason
          destructive
          confirmLabel={t('rules.deleteFuture')}
          onCancel={() => setDeleting(null)}
          onConfirm={(reason) => {
            const target = deleting
            setDeleting(null)
            if (target)
              void actions
                .remove(target.id, reason, false)
                .then(() => toast.success(t('rules.deleted')))
                .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      </SheetContent>
    </Sheet>
  )
}
