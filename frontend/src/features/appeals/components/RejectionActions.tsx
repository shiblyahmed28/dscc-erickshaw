import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useCounterAppeal } from '../api/appealApi'

interface Props {
  application: {
    id: string
    state: string
    appeal_deadline?: string | null
    rejection_letter_issued_at?: string | null
  }
}

/** Officer application page, rejected: the letter for the counter and filing an appeal for a walk-in. */
export function RejectionActions({ application: app }: Props) {
  const { t } = useTranslation('appeals')
  const lang = useLang()
  const apiError = useApiError()
  const file = useCounterAppeal(app.id)
  const [asking, setAsking] = useState(false)
  if (app.state !== 'REJECTED' && app.state !== 'APPEALED') return null
  return (
    <section
      aria-label={t('officer.title')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-sm font-semibold">{t('officer.title')}</h3>
      {app.appeal_deadline ? (
        <p className="m-0 text-sm">
          {t('officer.deadline', { date: formatDate(app.appeal_deadline, lang) })}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          className="min-h-11"
          onClick={() =>
            void openPdf(`/workflow/applications/${app.id}/rejection-letter/`).catch((e: unknown) =>
              toast.error(apiError(e)),
            )
          }
        >
          {t('officer.letter')}
        </Button>
        {app.state === 'REJECTED' ? (
          <Can perm="application.create_counter">
            <Button className="min-h-11" onClick={() => setAsking(true)}>
              {t('officer.fileAppeal')}
            </Button>
          </Can>
        ) : null}
      </div>
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          title={t('officer.fileTitle')}
          description={t('officer.fileHelp')}
          confirmLabel={t('officer.fileAppeal')}
          onCancel={() => setAsking(false)}
          onConfirm={(grounds) => {
            setAsking(false)
            file
              .mutateAsync(grounds)
              .then(() => toast.success(t('officer.filed')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </section>
  )
}
