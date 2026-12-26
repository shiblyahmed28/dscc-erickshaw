import { useState, type ChangeEvent, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { TextField } from '@/features/iam/components/fields'
import { Button } from '@/shared/components/ui/button'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useCitizenChassisPolicy,
  useClaimChassis,
  useWizardChassis,
  type ChassisClaim,
  type ChassisMatch,
  type ManualChassis,
} from '../../api/applicationApi'
import { useWizardMode } from '../WizardMode'
import { ManualChassisForm } from './ManualChassisForm'

/** What a pick sends back: the chassis record, and for a citizen the proof of the check. */
export interface ChassisPick {
  id: string
  claimToken?: string
}

/** Pick a chassis from the approved chassis master. Officers search by part of a chassis or motor
 * number and see its full status. A citizen types the chassis number and the sale code printed on
 * the sale invoice (or only the number, when their own NID is the recorded buyer); every miss shows
 * the same message (X2.2). A chassis can never be typed in as a new vehicle. */
export function ChassisPicker({
  applicationId,
  typed,
  saving,
  onPick,
  onManual,
}: {
  applicationId: string
  /** a chassis typed by hand that is being changed */
  typed?: ManualChassis
  saving: boolean
  onPick: (pick: ChassisPick) => void
  /** X16: a chassis the master does not have, typed by the applicant (only when DSCC allows it) */
  onManual: (value: ManualChassis) => void
}) {
  const citizen = useWizardMode() === 'citizen'
  return citizen ? (
    <CitizenCheck typed={typed} saving={saving} onPick={onPick} onManual={onManual} />
  ) : (
    <OfficerSearch
      applicationId={applicationId}
      typed={typed}
      saving={saving}
      onPick={onPick}
      onManual={onManual}
    />
  )
}

function CitizenCheck({
  typed,
  saving,
  onPick,
  onManual,
}: {
  typed?: ManualChassis
  saving: boolean
  onPick: (pick: ChassisPick) => void
  onManual: (value: ManualChassis) => void
}) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const [number, setNumber] = useState(typed?.chassis_no ?? '')
  const [code, setCode] = useState('')
  const check = useClaimChassis()
  const policy = useCitizenChassisPolicy()
  // X16: while the sale code is not asked, the field is not drawn; the citizen sees a simpler step
  const askCode = policy.data?.sale_code_required !== false
  const result: ChassisClaim | undefined = check.data
  const ready = !saving && !check.isPending && number.trim().length >= 4
  const submit = () => check.mutate({ chassis_no: number.trim(), sale_code: code.trim() })
  // an answer belongs to what was checked: it goes when the number or the code changes
  const edit = (set: (value: string) => void) => (e: ChangeEvent<HTMLInputElement>) => {
    set(e.target.value)
    if (!check.isIdle) check.reset()
  }
  const onEnter = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== 'Enter') return
    e.preventDefault()
    if (ready) submit()
  }
  return (
    <section
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      aria-label={t('vehicle.chassis.title')}
    >
      <h3 className="m-0 text-sm font-semibold">{t('vehicle.chassis.title')}</h3>
      <p className="m-0 text-xs text-muted">{t('vehicle.chassis.claimHint')}</p>
      <TextField
        label={t('vehicle.chassis.claimNumber')}
        value={number}
        autoComplete="off"
        dir="ltr"
        onChange={edit(setNumber)}
        onKeyDown={onEnter}
      />
      {askCode ? (
        <TextField
          label={t('vehicle.chassis.claimCode')}
          hint={t('vehicle.chassis.claimCodeHint')}
          value={code}
          autoComplete="off"
          dir="ltr"
          onChange={edit(setCode)}
          onKeyDown={onEnter}
        />
      ) : null}
      <div>
        <Button size="sm" disabled={!ready} onClick={submit}>
          {t('vehicle.chassis.claimCheck')}
        </Button>
      </div>
      {result && !result.found ? (
        <p role="status" className="m-0 text-sm text-bad" data-testid="chassis-refused">
          {lang === 'bn' ? result.message_bn : result.message_en}
        </p>
      ) : null}
      {result && !result.found && policy.data?.manual_allowed ? (
        <ManualChassisForm
          key={number.trim()}
          typed={typed}
          initialNumber={number.trim()}
          makers={policy.data.makers ?? []}
          saving={saving}
          onSubmit={onManual}
        />
      ) : null}
      {result?.found ? (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-line p-2">
          <span className="text-sm" data-testid="chassis-found">
            {pickLang(result as unknown as Record<string, unknown>, 'manufacturer_name', lang)}
            {result.model ? ` · ${result.model}` : ''}
          </span>
          <Button
            size="sm"
            className="ms-auto"
            disabled={saving}
            onClick={() => onPick({ id: result.chassis_master_id, claimToken: result.claim_token })}
          >
            {t('vehicle.chassis.use')}
          </Button>
        </div>
      ) : null}
      {check.isError ? (
        <p role="alert" className="m-0 text-sm text-bad">
          {t('vehicle.chassis.claimError')}
        </p>
      ) : null}
    </section>
  )
}

function OfficerSearch({
  applicationId,
  typed,
  saving,
  onPick,
  onManual,
}: {
  applicationId: string
  /** a chassis typed by hand that is being changed */
  typed?: ManualChassis
  saving: boolean
  onPick: (pick: ChassisPick) => void
  onManual: (value: ManualChassis) => void
}) {
  const { t } = useTranslation('applications')
  const lang = useLang()
  const [term, setTerm] = useState(typed?.chassis_no ?? '')
  const found = useWizardChassis(term, applicationId)
  const rows: ChassisMatch[] = found.data?.results ?? []
  const long = term.trim().length >= 4
  // "A-12" and "a12" are the same number to the server
  const norm = (v: string) => v.toUpperCase().replace(/[^A-Z0-9]/g, '')
  const known = rows.some((c) => [c.chassis_no, c.motor_no].some((n) => norm(n) === norm(term)))

  return (
    <section
      className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      aria-label={t('vehicle.chassis.title')}
    >
      <h3 className="m-0 text-sm font-semibold">{t('vehicle.chassis.title')}</h3>
      <TextField
        label={t('vehicle.chassis.search')}
        hint={t('vehicle.chassis.searchHint')}
        value={term}
        autoComplete="off"
        dir="ltr"
        onChange={(e) => setTerm(e.target.value)}
      />
      {long && rows.length > 0 ? (
        <ul className="m-0 grid list-none gap-2 p-0">
          {rows.map((c) => (
            <li
              key={c.id}
              data-testid={`chassis-${c.id}`}
              className="grid gap-1 rounded-md border border-line p-2"
            >
              <span className="flex flex-wrap items-center gap-2">
                <strong dir="ltr">{c.chassis_no}</strong>
                <span className="font-mono text-xs text-muted" dir="ltr">
                  {c.motor_no}
                </span>
                {c.selectable ? (
                  <Button
                    size="sm"
                    className="ms-auto"
                    disabled={saving}
                    onClick={() => onPick({ id: c.id })}
                  >
                    {t('vehicle.chassis.use')}
                  </Button>
                ) : null}
              </span>
              <span className="text-xs text-muted">
                {pickLang(c as unknown as Record<string, unknown>, 'manufacturer_name', lang)}
                {c.model ? ` · ${c.model}` : ''}
                {c.manufacture_year
                  ? ` · ${formatNumber(c.manufacture_year, lang).replace(/,/g, '')}`
                  : ''}
                {c.colour ? ` · ${c.colour}` : ''} ·{' '}
                {t('vehicle.chassis.passengers', {
                  count: formatNumber(c.passenger_capacity, lang),
                })}
              </span>
              <span className="text-xs" data-testid={`chassis-status-${c.id}`}>
                {t(`vehicle.chassis.approval.${c.approval_status}`)} ·{' '}
                {c.sold ? t('vehicle.chassis.sold') : t('vehicle.chassis.notSold')}
                {c.buyer
                  ? ` · ${t('vehicle.chassis.buyer')}: ${
                      (lang === 'bn' ? c.buyer.name_bn : c.buyer.name_en || c.buyer.name_bn) ||
                      t('vehicle.chassis.buyerUnknown')
                    }`
                  : ''}
                {c.registered ? ` · ${t('vehicle.chassis.registered')}` : ''}
                {c.frozen ? ` · ${t('vehicle.chassis.frozen')}` : ''}
              </span>
              {!c.selectable ? (
                <p role="status" className="m-0 text-sm text-bad">
                  {t(`vehicle.chassis.reason.${c.reason}`)}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {long && rows.length === 0 && !found.isFetching && found.isSuccess ? (
        <p className="m-0 text-sm text-muted">{t('vehicle.chassis.none')}</p>
      ) : null}
      {long && !known && !found.isFetching && found.data?.manual_allowed ? (
        <ManualChassisForm
          typed={typed}
          initialNumber={term.trim()}
          makers={found.data.makers ?? []}
          saving={saving}
          onSubmit={onManual}
        />
      ) : null}
    </section>
  )
}
