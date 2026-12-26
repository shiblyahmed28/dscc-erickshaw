import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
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
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useWardAreaText, useWardAreaTextSubmit, type TextPlan } from '../api/areaApi'

function PlanList({ title, rows }: { title: string; rows: string[] }) {
  const lang = useLang()
  if (rows.length === 0) return null
  return (
    <div>
      <h4 className="m-0 text-sm font-semibold">
        {title} ({formatNumber(rows.length, lang)})
      </h4>
      <ul className="m-0 pl-5 text-sm">
        {rows.map((r, i) => (
          <li key={`${r}-${i}`}>{r}</li>
        ))}
      </ul>
    </div>
  )
}

const label = (en: string, bn: string) => (bn ? `${en || '—'} | ${bn}` : en)

/** One area per line, `English | বাংলা`; saving shows a diff first, then applies it. */
export function WardTextEditor({ wardId, onClose }: { wardId: string; onClose: () => void }) {
  const { t } = useTranslation('geo')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const current = useWardAreaText(wardId)
  const submit = useWardAreaTextSubmit(wardId)
  const [typed, setTyped] = useState<string | null>(null)
  const text = typed ?? current.data?.text ?? ''
  const [plan, setPlan] = useState<TextPlan | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  const send = (apply: boolean) => {
    setMessage(null)
    submit.mutate(
      { text, apply },
      {
        onSuccess: (p) => {
          setPlan(p)
          if (apply) {
            toast.success(t('areas.textSaved'))
            onClose()
          }
        },
        onError: (e) => setMessage(apiError(e)),
      },
    )
  }
  const n = (v: number) => formatNumber(v, lang)
  const changes =
    plan !== null &&
    plan.added.length + plan.renamed.length + plan.reactivated.length + plan.deactivated.length > 0

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t('areas.editTitle')}</DialogTitle>
          <DialogDescription>{t('areas.editHint')}</DialogDescription>
        </DialogHeader>
        <label className="grid gap-1 text-sm">
          {t('areas.textLabel')}
          <textarea
            className="min-h-56 rounded-md border border-line bg-surface p-2 font-mono text-sm"
            value={text}
            onChange={(e) => {
              setTyped(e.target.value)
              setPlan(null)
            }}
          />
        </label>
        {plan ? (
          <div
            className="grid gap-2 rounded-md border border-line p-3"
            aria-label={t('areas.diff')}
          >
            <p className="m-0 text-sm font-medium">
              {changes ? t('areas.diff') : t('areas.noChanges')} ·{' '}
              {t('areas.unchanged', { count: n(plan.unchanged) })}
            </p>
            <PlanList
              title={t('areas.added')}
              rows={plan.added.map((r) => label(r.name_en, r.name_bn))}
            />
            <PlanList
              title={t('areas.renamed')}
              rows={plan.renamed.map(
                (r) => `${label(r.from_en, r.from_bn)} → ${label(r.name_en, r.name_bn)}`,
              )}
            />
            <PlanList
              title={t('areas.reactivated')}
              rows={plan.reactivated.map((r) => label(r.name_en, r.name_bn))}
            />
            <PlanList
              title={t('areas.deactivated')}
              rows={plan.deactivated.map((r) => label(r.name_en, r.name_bn))}
            />
            {plan.duplicate_lines.length > 0 ? (
              <p className="m-0 text-sm text-warn">
                {t('areas.duplicates', { lines: plan.duplicate_lines.map(n).join(', ') })}
              </p>
            ) : null}
            {plan.invalid_lines.length > 0 ? (
              <p className="m-0 text-sm text-warn">
                {t('areas.invalidLines', { lines: plan.invalid_lines.map(n).join(', ') })}
              </p>
            ) : null}
          </div>
        ) : null}
        {message ? (
          <p role="alert" className="m-0 text-bad">
            {message}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            {tc('action.cancel')}
          </Button>
          <Button variant="ghost" disabled={submit.isPending} onClick={() => send(false)}>
            {t('areas.preview')}
          </Button>
          <Button disabled={!plan || !changes || submit.isPending} onClick={() => send(true)}>
            {t('areas.apply')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
