import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatNumber, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type Answer,
  type ChecklistItem,
  type ChecklistKind,
  type ChecklistRunDetail,
  openChecklistPdf,
  useRun,
  useRunActions,
} from '../api/checklistApi'

const EMPTY: Answer = { yes: null, number: null, text: '', remarks: '', photo: null }

function Fill({ run }: { run: ChecklistRunDetail }) {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const { save, sign } = useRunActions(run.id)
  const [edits, setEdits] = useState<Record<string, Answer>>({})
  const [signing, setSigning] = useState(false)
  const editable = run.status === 'DRAFT' && access.hasAny('checklist.fill')
  const digits = (v: string) => (lang === 'bn' ? toBnDigits(v) : v)
  const answer = (key: string): Answer => edits[key] ?? run.answers[key] ?? EMPTY
  const set = (key: string, patch: Partial<Answer>) =>
    setEdits((v) => ({ ...v, [key]: { ...(v[key] ?? run.answers[key] ?? EMPTY), ...patch } }))
  const failed = (e: unknown) => toast.error(apiError(e))
  const dirty = Object.keys(edits).length > 0

  const limitText = (key: string): string => {
    const limit = run.limits[key]
    if (!limit) return ''
    const min = limit.min === null ? null : digits(String(Number(limit.min)))
    const max = limit.max === null ? null : digits(String(Number(limit.max)))
    if (min !== null && max !== null) return t('checklist.between', { min, max })
    if (max !== null) return t('checklist.atMost', { max })
    return min !== null ? t('checklist.atLeast', { min }) : ''
  }

  const field = (key: string, item: ChecklistItem) => {
    const a = answer(key)
    const id = `item-${key}`
    const name = lang === 'bn' ? item.name_bn : item.name_en
    if (item.item_type === 'YES_NO')
      return (
        <fieldset className="m-0 flex flex-wrap gap-4 border-0 p-0">
          <legend className="sr-only">{name}</legend>
          {([true, false] as const).map((v) => (
            <label key={String(v)} className="flex min-h-11 items-center gap-2">
              <input
                type="radio"
                name={id}
                checked={a.yes === v}
                disabled={!editable}
                onChange={() => set(key, { yes: v })}
              />
              {v ? t('checklist.yes') : t('checklist.no')}
            </label>
          ))}
        </fieldset>
      )
    if (item.item_type === 'TEXT')
      return (
        <Input
          aria-label={`${name}: ${t('checklist.text')}`}
          className="min-h-11"
          value={a.text}
          disabled={!editable}
          maxLength={1000}
          onChange={(e) => set(key, { text: e.target.value })}
        />
      )
    const label =
      item.item_type === 'SCORE'
        ? t('checklist.score', { max: digits(String(Number(item.max_score ?? 0))) })
        : `${t('checklist.number')}${item.unit ? ` (${item.unit})` : ''}`
    return (
      <label className="grid gap-1 text-sm">
        <span>
          {label}
          {limitText(key) ? ` · ${t('checklist.limit')}: ${limitText(key)}` : ''}
        </span>
        <Input
          aria-label={`${name}: ${label}`}
          type="number"
          step="any"
          inputMode="decimal"
          className="min-h-11 max-w-48"
          // the server keeps two decimals: a count of 12 came back as "12.00"
          value={edits[key] || a.number === null ? (a.number ?? '') : String(Number(a.number))}
          disabled={!editable}
          onChange={(e) => set(key, { number: e.target.value || null })}
        />
      </label>
    )
  }

  const saveAll = (then?: () => void) =>
    save.mutate(
      Object.entries(edits).map(([item, a]) => ({
        item,
        yes: a.yes,
        number: a.number,
        text: a.text,
        remarks: a.remarks,
        photo: a.photo,
      })),
      {
        onSuccess: () => {
          setEdits({})
          if (then) then()
          else toast.success(t('checklist.saved'))
        },
        onError: failed,
      },
    )

  return (
    <div className="grid gap-4">
      {run.template.sections.map((section) => {
        const done = run.summary.sections?.find((s) => s.code === section.code)
        return (
          <section
            key={section.code}
            className="grid gap-2"
            aria-label={lang === 'bn' ? section.name_bn : section.name_en}
          >
            <h2 className="m-0 text-base font-semibold">
              {lang === 'bn' ? section.name_bn : section.name_en}
              {done ? (
                <span className="text-sm font-normal text-muted">
                  {' '}
                  · {t('checklist.percent', { percent: digits(String(Number(done.percent))) })}
                  {done.pass_mark
                    ? ` · ${t('checklist.passMark', { mark: digits(done.pass_mark) })}`
                    : ''}{' '}
                  · {t(`checklist.result.${done.passed ? 'PASS' : 'FAIL'}`)}
                </span>
              ) : null}
            </h2>
            <ul className="m-0 grid list-none gap-2 p-0">
              {section.items.map((item) => {
                const key = `${section.code}.${item.code}`
                const a = answer(key)
                return (
                  <li key={key} className="grid gap-2 rounded-xl border border-line bg-surface p-3">
                    <span className="font-medium">
                      {lang === 'bn' ? item.name_bn : item.name_en}{' '}
                      <span className="text-xs text-muted">
                        (
                        {[
                          // a required photo blocks signing, so the item is not "optional" (B-053)
                          item.is_mandatory
                            ? t('checklist.mandatory')
                            : item.photo_required
                              ? ''
                              : t('checklist.optional'),
                          item.photo_required ? t('checklist.photoRequired') : '',
                        ]
                          .filter(Boolean)
                          .join(' · ')}
                        )
                      </span>
                      {run.status === 'SIGNED' && a.passed === false ? (
                        <StatusChip variant="critical">{t('checklist.result.FAIL')}</StatusChip>
                      ) : null}
                    </span>
                    {field(key, item)}
                    {editable ? (
                      <Input
                        aria-label={`${lang === 'bn' ? item.name_bn : item.name_en}: ${t('checklist.remarks')}`}
                        placeholder={t('checklist.remarks')}
                        className="min-h-11"
                        value={a.remarks}
                        maxLength={300}
                        onChange={(e) => set(key, { remarks: e.target.value })}
                      />
                    ) : a.remarks ? (
                      <span className="text-sm text-muted">{a.remarks}</span>
                    ) : null}
                    {a.photo ? (
                      <span className="text-sm text-muted">{t('checklist.photoAdded')}</span>
                    ) : null}
                    {editable ? (
                      <FileUpload
                        purpose="CHECKLIST_PHOTO"
                        onUploaded={(file) => set(key, { photo: file.id })}
                      />
                    ) : null}
                  </li>
                )
              })}
            </ul>
          </section>
        )
      })}

      {run.status === 'SIGNED' ? (
        <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
          <StatusChip variant={run.result === 'PASS' ? 'good' : 'critical'}>
            {t(`checklist.result.${run.result === 'PASS' ? 'PASS' : 'FAIL'}`)}
          </StatusChip>
          <p className="m-0">
            {t('checklist.total')}: {digits(String(Number(run.total_points ?? 0)))} /{' '}
            {digits(String(Number(run.max_points ?? 0)))} ·{' '}
            {t('checklist.percent', { percent: digits(String(Number(run.percent ?? 0))) })}
          </p>
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            onClick={() => void openChecklistPdf(run.id).catch(failed)}
          >
            {t('checklist.pdf')}
          </Button>
        </section>
      ) : null}

      {editable ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            className="min-h-11"
            disabled={!dirty || save.isPending}
            onClick={() => saveAll()}
          >
            {t('checklist.save')}
          </Button>
          <Button
            className="min-h-11"
            disabled={sign.isPending || save.isPending}
            onClick={() => (dirty ? saveAll(() => setSigning(true)) : setSigning(true))}
          >
            {t('checklist.sign')}
          </Button>
          {run.missing.length > 0 ? (
            <span className="text-sm text-muted">
              {t('checklist.missing', { n: formatNumber(run.missing.length, lang) })}
            </span>
          ) : null}
        </div>
      ) : null}
      <ConfirmDialog
        open={signing}
        title={t('checklist.sign')}
        description={t('checklist.signHelp')}
        onCancel={() => setSigning(false)}
        onConfirm={() => {
          sign.mutate(undefined, {
            onSuccess: () => toast.success(t('checklist.signed')),
            onError: failed,
          })
          setSigning(false)
        }}
      />
    </div>
  )
}

/** Fill, sign and print one scored checklist (X3.3). */
export default function ChecklistRunPage() {
  const { t } = useTranslation('appointments')
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useRun(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const run = q.data
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t(`checklist.kind.${run.kind as ChecklistKind}`)}
        subtitle={`${run.application_no} · ${t(`checklist.status.${run.status ?? 'DRAFT'}`)}`}
      />
      <Can perm={['page.applications', 'page.approvals']}>
        <Link
          to={`/licence-applications/${run.application}`}
          className="inline-block min-h-11 content-center underline"
        >
          {t('checklist.back')}
        </Link>
      </Can>
      <Fill key={run.id} run={run} />
    </div>
  )
}
