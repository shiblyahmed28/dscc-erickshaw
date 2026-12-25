import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import { acceptFor } from '@/shared/files/validation'
import { uploadFile } from '@/shared/files/upload'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  registrationFile,
  type PrintKind,
  useCardOwnerPhoto,
  useCardReprintDefect,
  usePrintActions,
  usePrintStatus,
  useRegenerate,
  useReissueQr,
} from '../api/registrationApi'
import type { Registration } from '../types'
import { RequestDialog, type RequestKind } from './RequestDialog'
import { RegistrationPlate } from './RegistrationPlate'
import { type ServiceKind, ServiceRequestDialog } from './ServiceRequestDialog'
import { StandingActions } from './StandingActions'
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
  const [service, setService] = useState<ServiceKind | null>(null)
  const live = reg.status === 'ACTIVE' || reg.status === 'SUSPENDED'
  const open = (kind: 'plate' | 'blue-book') =>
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
      {reg.previous_numbers && reg.previous_numbers.length > 0 ? (
        <ul className="m-0 grid list-none gap-1 p-0 text-sm text-muted">
          {reg.previous_numbers.map((old) => (
            <li key={old.until}>
              {t('previousNumber', {
                number: lang === 'bn' ? old.plate_no_bn : old.plate_no_en,
                until: d(old.until),
              })}
            </li>
          ))}
        </ul>
      ) : null}
      {reg.status === 'SUSPENDED' && reg.status_reason ? (
        <p className="m-0 text-sm text-bad">
          {t('standing.because', { reason: reg.status_reason })}
        </p>
      ) : null}
      {reg.reasons.length > 0 ? (
        <ul className="m-0 grid gap-1 ps-5 text-sm text-warn">
          {reg.reasons.map((r) => (
            <li key={r}>{t(`reason.${r}`, r)}</li>
          ))}
        </ul>
      ) : null}
      <div className="flex flex-wrap gap-2">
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
          {live ? (
            <Button variant="outline" className="min-h-11" onClick={() => setAsking(true)}>
              {t('reissueQr')}
            </Button>
          ) : null}
        </Can>
      </div>
      {live ? (
        <Can perm="application.create_counter">
          <div className="flex flex-wrap gap-2">
            {(['OWNER_CHANGE', 'VEHICLE_CHANGE', 'DRIVER_CHANGE'] as const).map((kind) => (
              <Button
                key={kind}
                variant="outline"
                className="min-h-11"
                onClick={() => setService(kind)}
              >
                {t(`service.title.${kind}`)}
              </Button>
            ))}
          </div>
        </Can>
      ) : null}
      {service ? (
        <ServiceRequestDialog
          kind={service}
          registrationId={reg.id}
          vehicleId={reg.vehicle_id}
          onClose={() => setService(null)}
        />
      ) : null}
      <StandingActions reg={reg} />
      <Can perm="registration.print_plate">
        <DocPrint regId={reg.id} kind="plate" />
      </Can>
      <Can perm="registration.print_card">
        <DocPrint regId={reg.id} kind="card" />
      </Can>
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

/** Print the plate or the card: the checks, the print-fee invoice and the PDF (R5.2, R5.3). */
function DocPrint({ regId, kind }: { regId: string; kind: PrintKind }) {
  const { t } = useTranslation('registration')
  const apiError = useApiError()
  const status = usePrintStatus(regId, kind)
  const { invoice, print } = usePrintActions(regId, kind)
  const photoPicker = useRef<HTMLInputElement>(null)
  const addPhoto = useCardOwnerPhoto(regId)
  const reprint = useCardReprintDefect(regId)
  const [reprinting, setReprinting] = useState(false)
  const mayReprint = useAccess().hasAny('card.reprint_defect')
  const s = status.data
  if (!s) return null
  const noPhoto = kind === 'card' && s.has_photo === false
  // a card printed with a wrong picture: a new photo, then the free re-print
  const canReplace = kind === 'card' && mayReprint && Boolean(s.last_print)
  const pickPhoto = (file: File | undefined) => {
    if (!file) return
    void uploadFile({ file, purpose: 'PERSON_DOC' })
      .then((uploaded) => addPhoto.mutateAsync(uploaded.id))
      .then(() => toast.success(t('card.photoAdded')))
      .catch((e: unknown) => toast.error(apiError(e)))
  }
  const run = (m: typeof print | typeof invoice) =>
    m
      .mutateAsync()
      .then((r) => {
        if ('url' in r) window.open(r.url, '_blank', 'noopener')
        else toast.success(t(`${kind}.invoiceMade`, { no: r.invoice_no }))
      })
      .catch((e: unknown) => toast.error(apiError(e)))
  const download = () =>
    void openPdf(registrationFile(regId, kind)).catch((e: unknown) => toast.error(apiError(e)))
  return (
    <section
      className="grid gap-2 rounded-2xl border border-line bg-surface p-3"
      aria-label={t(`${kind}.title`)}
      data-testid={`${kind}-print`}
    >
      <h3 className="m-0 text-sm font-semibold">{t(`${kind}.title`)}</h3>
      {s.reasons.length > 0 ? (
        <ul className="m-0 grid gap-1 ps-5 text-sm text-warn">
          {s.reasons.map((r) => (
            <li key={r}>
              {t(`${kind}.reason.${r}`, { invoices: s.unpaid_invoices.join(', ') || '-' })}
            </li>
          ))}
        </ul>
      ) : noPhoto ? null : (
        <p className="m-0 text-sm text-muted">{t(`${kind}.ready`)}</p>
      )}
      {noPhoto ? (
        <p className="m-0 text-sm text-warn" role="alert">
          {t('card.noPhoto')}
        </p>
      ) : null}
      {canReplace && !noPhoto ? (
        <p className="m-0 text-sm text-muted">{t('card.replaceHint')}</p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {noPhoto || canReplace ? (
          <>
            <input
              ref={photoPicker}
              type="file"
              className="hidden"
              accept={acceptFor('PERSON_DOC')}
              data-testid="card-photo-input"
              onChange={(e) => {
                pickPhoto(e.target.files?.[0])
                e.target.value = ''
              }}
            />
            <Button
              variant="outline"
              className="min-h-11"
              disabled={addPhoto.isPending}
              onClick={() => photoPicker.current?.click()}
            >
              {t(noPhoto ? 'card.uploadPhoto' : 'card.replacePhoto')}
            </Button>
          </>
        ) : null}
        {s.can_create_fee_invoice ? (
          <Button
            variant="outline"
            className="min-h-11"
            disabled={invoice.isPending}
            onClick={() => void run(invoice)}
          >
            {t(`${kind}.createInvoice`)}
          </Button>
        ) : null}
        <Button
          className="min-h-11"
          disabled={!s.can_print || noPhoto || print.isPending}
          onClick={() => void run(print)}
        >
          {t(`${kind}.print`)}
        </Button>
        {s.last_print ? (
          <Button variant="outline" className="min-h-11" onClick={download}>
            {t(`${kind}.download`)}
          </Button>
        ) : null}
        {kind === 'card' && s.last_print ? (
          <Can perm="card.reprint_defect">
            <Button
              variant="outline"
              className="min-h-11"
              disabled={reprint.isPending}
              onClick={() => setReprinting(true)}
            >
              {t('card.reprintDefect')}
            </Button>
          </Can>
        ) : null}
      </div>
      {reprinting ? (
        <ConfirmDialog
          open
          requireReason
          title={t('card.reprintTitle')}
          description={t('card.reprintHelp')}
          confirmLabel={t('card.reprintDefect')}
          onCancel={() => setReprinting(false)}
          onConfirm={(reason) => {
            setReprinting(false)
            reprint
              .mutateAsync(reason)
              .then((r) => window.open(r.url, '_blank', 'noopener'))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </section>
  )
}
