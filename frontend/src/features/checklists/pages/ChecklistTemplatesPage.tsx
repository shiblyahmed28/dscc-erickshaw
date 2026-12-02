import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type ChecklistItem,
  type ChecklistItemType,
  type ChecklistKind,
  type ChecklistSection,
  type ChecklistTemplate,
  KINDS,
  type PublishBody,
  useCurrentTemplates,
  usePublishTemplate,
} from '../api/checklistApi'

const TYPES: ChecklistItemType[] = ['YES_NO', 'SCORE', 'NUMBER', 'TEXT']
type TextKey =
  | 'max_score'
  | 'min_value'
  | 'max_value'
  | 'min_setting'
  | 'max_setting'
  | 'target_value'
  | 'tolerance_setting'
  | 'unit'
const NUMBER_FIELDS: [TextKey, string][] = [
  ['min_value', 'minValue'],
  ['max_value', 'maxValue'],
  ['min_setting', 'minSetting'],
  ['max_setting', 'maxSetting'],
  ['target_value', 'target'],
  ['tolerance_setting', 'tolerance'],
  ['unit', 'unit'],
]

/** The first `<prefix>_<n>` not used yet (codes must be unique). */
const freeCode = (prefix: string, used: string[]): string => {
  let n = used.length + 1
  while (used.includes(`${prefix}_${n}`)) n += 1
  return `${prefix}_${n}`
}

const newItem = (used: string[]): ChecklistItem => ({
  code: freeCode('item', used),
  name_bn: '',
  name_en: '',
  item_type: 'YES_NO',
  weight: '1',
  is_mandatory: true,
  photo_required: false,
})
const newSection = (used: string[]): ChecklistSection => ({
  code: freeCode('section', used),
  name_bn: '',
  name_en: '',
  items: [newItem([])],
})

const draftOf = (kind: ChecklistKind, t: ChecklistTemplate | undefined): PublishBody => ({
  kind,
  name_bn: t?.name_bn ?? '',
  name_en: t?.name_en ?? '',
  pass_percent: t?.pass_percent ?? null,
  pass_setting: t?.pass_setting ?? '',
  sections: t ? structuredClone(t.sections) : [newSection([])],
})

function Editor({ initial, onClose }: { initial: PublishBody; onClose: () => void }) {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const publish = usePublishTemplate()
  const [draft, setDraft] = useState(initial)

  const setSection = (i: number, patch: Partial<ChecklistSection>) =>
    setDraft((d) => ({
      ...d,
      sections: d.sections.map((s, n) => (n === i ? { ...s, ...patch } : s)),
    }))
  const setItem = (i: number, j: number, patch: Partial<ChecklistItem>) =>
    setSection(i, {
      items: (draft.sections[i]?.items ?? []).map((item, n) =>
        n === j ? { ...item, ...patch } : item,
      ),
    })
  const text = (label: string, value: string, change: (v: string) => void) => (
    <TextField label={label} value={value} onChange={(e) => change(e.target.value)} />
  )

  return (
    <form
      className="grid gap-4 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        publish.mutate(draft, {
          onSuccess: (made) => {
            toast.success(t('templates.published', { n: formatNumber(made.version, lang) }))
            onClose()
          },
          onError: (err) => toast.error(apiError(err)),
        })
      }}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        {text(t('templates.nameBn'), draft.name_bn, (v) => setDraft({ ...draft, name_bn: v }))}
        {text(t('templates.nameEn'), draft.name_en, (v) => setDraft({ ...draft, name_en: v }))}
        {text(t('templates.passPercent'), draft.pass_percent ?? '', (v) =>
          setDraft({ ...draft, pass_percent: v || null }),
        )}
        {text(t('templates.passSetting'), draft.pass_setting, (v) =>
          setDraft({ ...draft, pass_setting: v }),
        )}
      </div>

      {draft.sections.map((section, i) => (
        <fieldset key={i} className="grid gap-3 rounded-xl border border-line p-3">
          <legend className="px-1 font-semibold">
            {t('templates.section')} {formatNumber(i + 1, lang)}
          </legend>
          <div className="grid gap-3 sm:grid-cols-3">
            {text(t('templates.code'), section.code, (v) => setSection(i, { code: v }))}
            {text(t('templates.nameBn'), section.name_bn, (v) => setSection(i, { name_bn: v }))}
            {text(t('templates.nameEn'), section.name_en, (v) => setSection(i, { name_en: v }))}
            {text(t('templates.passPercent'), section.pass_percent ?? '', (v) =>
              setSection(i, { pass_percent: v || null }),
            )}
            {text(t('templates.passSetting'), section.pass_setting ?? '', (v) =>
              setSection(i, { pass_setting: v }),
            )}
          </div>
          {section.items.map((item, j) => (
            <div key={j} className="grid gap-3 border-t border-line pt-3">
              <span className="text-sm font-medium">
                {t('templates.item')} {formatNumber(j + 1, lang)}
              </span>
              <div className="grid gap-3 sm:grid-cols-3">
                {text(t('templates.code'), item.code, (v) => setItem(i, j, { code: v }))}
                {text(t('templates.nameBn'), item.name_bn, (v) => setItem(i, j, { name_bn: v }))}
                {text(t('templates.nameEn'), item.name_en, (v) => setItem(i, j, { name_en: v }))}
                <Field label={t('templates.type')}>
                  {(id) => (
                    <select
                      id={id}
                      className={selectClass}
                      value={item.item_type}
                      onChange={(e) =>
                        setItem(i, j, { item_type: e.target.value as ChecklistItemType })
                      }
                    >
                      {TYPES.map((k) => (
                        <option key={k} value={k}>
                          {t(`templates.types.${k}`)}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
                {text(t('templates.weight'), item.weight, (v) => setItem(i, j, { weight: v }))}
                {item.item_type === 'SCORE'
                  ? text(t('templates.maxScore'), item.max_score ?? '', (v) =>
                      setItem(i, j, { max_score: v || null }),
                    )
                  : null}
                {item.item_type === 'NUMBER'
                  ? NUMBER_FIELDS.map(([key, label]) => (
                      <TextField
                        key={key}
                        label={t(`templates.${label as 'unit'}`)}
                        value={String(item[key] ?? '')}
                        onChange={(e) => {
                          const v = e.target.value
                          const nullable = key.endsWith('_value')
                          setItem(i, j, { [key]: nullable ? v || null : v })
                        }}
                      />
                    ))
                  : null}
              </div>
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex min-h-11 items-center gap-2">
                  <input
                    type="checkbox"
                    checked={item.is_mandatory}
                    onChange={(e) => setItem(i, j, { is_mandatory: e.target.checked })}
                  />
                  {t('templates.mandatory')}
                </label>
                <label className="flex min-h-11 items-center gap-2">
                  <input
                    type="checkbox"
                    checked={item.photo_required}
                    onChange={(e) => setItem(i, j, { photo_required: e.target.checked })}
                  />
                  {t('templates.photoRequired')}
                </label>
                <Button
                  type="button"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setSection(i, { items: section.items.filter((_, n) => n !== j) })}
                >
                  {t('templates.remove')}
                </Button>
              </div>
            </div>
          ))}
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() =>
                setSection(i, {
                  items: [...section.items, newItem(section.items.map((x) => x.code))],
                })
              }
            >
              {t('templates.addItem')}
            </Button>
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() =>
                setDraft({ ...draft, sections: draft.sections.filter((_, n) => n !== i) })
              }
            >
              {t('templates.remove')}
            </Button>
          </div>
        </fieldset>
      ))}
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="outline"
          className="min-h-11"
          onClick={() =>
            setDraft({
              ...draft,
              sections: [...draft.sections, newSection(draft.sections.map((s) => s.code))],
            })
          }
        >
          {t('templates.addSection')}
        </Button>
        <Button type="submit" className="min-h-11" disabled={publish.isPending}>
          {t('templates.publish')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onClose}>
          {t('back')}
        </Button>
      </div>
    </form>
  )
}

/** Checklist templates (administrators): a change publishes a new version (X3.3). */
export default function ChecklistTemplatesPage() {
  const { t } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const q = useCurrentTemplates()
  const [editing, setEditing] = useState<ChecklistKind | null>(null)
  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const current = new Map((q.data ?? []).map((tpl) => [tpl.kind as ChecklistKind, tpl]))

  return (
    <div className="grid gap-4">
      <PageHeader title={t('templates.title')} subtitle={t('templates.help')} />
      {current.size === 0 ? <EmptyState title={t('templates.none')} /> : null}
      <ul className="m-0 grid list-none gap-3 p-0">
        {KINDS.map((kind) => {
          const tpl = current.get(kind)
          return (
            <li key={kind} className="grid gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface p-3">
                <span>
                  <span className="font-semibold">{t(`checklist.kind.${kind}`)}</span>
                  <span className="block text-sm text-muted">
                    {tpl
                      ? `${lang === 'bn' ? tpl.name_bn : tpl.name_en} · ${t('templates.version', { n: formatNumber(tpl.version, lang) })}`
                      : t('templates.none')}
                  </span>
                </span>
                <Button
                  variant="outline"
                  className="min-h-11"
                  aria-expanded={editing === kind}
                  onClick={() => setEditing(editing === kind ? null : kind)}
                >
                  {t('templates.edit')}
                </Button>
              </div>
              {editing === kind ? (
                <Editor
                  key={tpl?.id ?? kind}
                  initial={draftOf(kind, tpl)}
                  onClose={() => setEditing(null)}
                />
              ) : null}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
