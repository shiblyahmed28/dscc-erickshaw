import { useTranslation } from 'react-i18next'
import { TextField } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import { StatusChip } from '@/shared/components/StatusChip'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { REGULARISE_DOCS, REQUIRED_DOCS } from '../../types'
import { StepMessages } from '../Messages'
import type { StepProps } from '../StepContext'
import { useWizardMode, WIZARD_PATHS } from '../WizardMode'

type Item = { key: string; file_id: string }

/** The checklist of papers handed over at the counter: a scan per item, plus the receipt number. */
export function DocumentsStep({ draft, value, info, saving, onChange }: StepProps) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const mode = useWizardMode()
  const citizen = mode === 'citizen'
  const wanted =
    draft.type === 'REGULARISE' ? [...REQUIRED_DOCS, ...REGULARISE_DOCS] : REQUIRED_DOCS
  const docs = wanted.filter(
    (d) => !citizen || (d.key !== 'fee_receipt' && d.key !== 'signed_form'), // paid and declared online
  )
  const items = (value.items as Item[] | undefined) ?? []
  const receipt = String(value.receipt_no ?? '')
  const send = (next: Item[], receipt_no = receipt) =>
    onChange({ receipt_no, items: next }, { save: true })

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">
        {t(citizen ? 'documents.hintOnline' : 'documents.hint')}
      </p>
      {citizen ? null : (
        <TextField
          label={t('documents.receipt')}
          hint={t('documents.receiptHint')}
          value={receipt}
          onChange={(e) => onChange({ receipt_no: e.target.value, items })}
          dir="ltr"
        />
      )}
      <ul className="m-0 grid list-none gap-3 p-0" aria-label={t('documents.title')}>
        {docs.map((d) => {
          const mine = items.filter((i) => i.key === d.key)
          return (
            <li
              key={d.key}
              data-testid={`doc-${d.key}`}
              className="grid gap-2 rounded-xl border border-line bg-surface p-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{t(`documents.items.${d.key}`)}</span>
                <StatusChip variant={d.required ? 'critical' : 'neutral'}>
                  {d.required ? t('documents.required') : t('documents.optional')}
                </StatusChip>
                <span className="text-xs text-muted">
                  {t('documents.uploaded', { count: formatNumber(mine.length, lang) })}
                  {d.count > 1 ? ` / ${formatNumber(d.count, lang)}` : ''}
                </span>
              </div>
              {mine.map((m, i) => (
                <div key={m.file_id} className="flex items-center gap-2 text-xs text-muted">
                  <span>✓ {formatNumber(i + 1, lang)}</span>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => send(items.filter((x) => x.file_id !== m.file_id))}
                  >
                    {t('documents.remove')}
                  </Button>
                </div>
              ))}
              {mine.length < d.count || d.count === 1 ? (
                <FileUpload
                  purpose="APPLICATION_DOC"
                  endpoint={WIZARD_PATHS[mode].upload}
                  disabled={saving}
                  onUploaded={(f) =>
                    send([
                      ...items.filter((x) => d.count > 1 || x.key !== d.key),
                      { key: d.key, file_id: f.id },
                    ])
                  }
                />
              ) : null}
            </li>
          )
        })}
      </ul>
      {info?.saved ? <StepMessages errors={info.errors} warnings={info.warnings} /> : null}
    </div>
  )
}
