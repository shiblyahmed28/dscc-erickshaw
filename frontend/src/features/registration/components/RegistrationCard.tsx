import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { registrationFile, useRegenerate, useReissueQr } from '../api/registrationApi'
import type { Registration } from '../types'
import { RequestDialog, type RequestKind } from './RequestDialog'
import { RegistrationPlate } from './RegistrationPlate'
import { StatusWordChip } from './StatusWordChip'

/** One registration: plate with QR, dates, why it is not eligible, downloads and (permitted) actions. */
export function RegistrationCard({ reg }: { reg: Registration }) {
  const { t } = useTranslation('registration')
  const lang = useLang()
  const apiError = useApiError()
  const regenerate = useRegenerate(reg.id)
  const reissue = useReissueQr(reg.id)
  const [asking, setAsking] = useState(false)
  const [requesting, setRequesting] = useState<RequestKind | null>(null)
  const live = reg.status === 'ACTIVE' || reg.status === 'SUSPENDED'
  const open = (kind: 'plate' | 'plate-sheet' | 'blue-book') =>
    void openPdf(registrationFile(reg.id, kind)).catch((e: unknown) => toast.error(apiError(e)))
  const d = (v: string) => formatDate(v, lang)

  return (
    <div className="grid gap-3">
      <RegistrationPlate
        plateBn={reg.plate_no_bn}
        plateEn={reg.plate_no_en}
        colour={reg.zone.colour_hex}
        qr={reg.qr_svg}
      />
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold" dir="ltr">
          {reg.registration_no}
        </span>
        <StatusWordChip status={reg.status_word} />
      </div>
      <dl className="m-0 grid gap-2 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-xs text-muted">{t('registeredOn')}</dt>
          <dd className="m-0">{d(reg.first_registered_on)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('validUntil')}</dt>
          <dd className="m-0">{d(reg.valid_until)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t('lifeEnd')}</dt>
          <dd className="m-0">{d(reg.economic_life_end)}</dd>
        </div>
      </dl>
      {reg.reasons.length > 0 ? (
        <ul className="m-0 grid gap-1 ps-5 text-sm text-warn">
          {reg.reasons.map((r) => (
            <li key={r}>{t(`reason.${r}`, r)}</li>
          ))}
        </ul>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Can perm="registration.print_plate">
          <Button variant="outline" className="min-h-11" onClick={() => open('plate')}>
            {t('plateDownload')}
          </Button>
          <Button variant="outline" className="min-h-11" onClick={() => open('plate-sheet')}>
            {t('sheetDownload')}
          </Button>
        </Can>
        <Can perm="registration.issue_documents">
          <Button variant="outline" className="min-h-11" onClick={() => open('blue-book')}>
            {t('blueBook')}
          </Button>
          <Button
            variant="outline"
            className="min-h-11"
            disabled={regenerate.isPending}
            onClick={() =>
              regenerate
                .mutateAsync()
                .then(() => toast.success(t('regenerated')))
                .catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('regenerate')}
          </Button>
          <Button variant="outline" className="min-h-11" onClick={() => setAsking(true)}>
            {t('reissueQr')}
          </Button>
        </Can>
      </div>
      {live ? (
        <div className="flex flex-wrap gap-2">
          <Can perm="registration.transfer">
            <Button
              variant="outline"
              className="min-h-11"
              onClick={() => setRequesting('TRANSFER')}
            >
              {t('request.button.TRANSFER')}
            </Button>
          </Can>
          <Can perm="registration.issue_documents">
            <Button
              variant="outline"
              className="min-h-11"
              onClick={() => setRequesting('DUPLICATE_PLATE')}
            >
              {t('request.button.DUPLICATE_PLATE')}
            </Button>
            <Button
              variant="outline"
              className="min-h-11"
              onClick={() => setRequesting('DUPLICATE_BLUE_BOOK')}
            >
              {t('request.button.DUPLICATE_BLUE_BOOK')}
            </Button>
          </Can>
          <Can perm="registration.cancel">
            <Button variant="outline" className="min-h-11" onClick={() => setRequesting('CANCEL')}>
              {t('request.button.CANCEL')}
            </Button>
          </Can>
        </div>
      ) : null}
      {requesting ? (
        <RequestDialog
          kind={requesting}
          endpoint={`/fleet/registrations/${reg.id}/requests/`}
          onClose={() => setRequesting(null)}
        />
      ) : null}
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          destructive
          title={t('reissueTitle', { no: reg.registration_no })}
          description={t('reissueHelp')}
          confirmLabel={t('reissueQr')}
          onCancel={() => setAsking(false)}
          onConfirm={(reason) => {
            setAsking(false)
            reissue
              .mutateAsync(reason)
              .then(() => toast.success(t('reissued')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </div>
  )
}
