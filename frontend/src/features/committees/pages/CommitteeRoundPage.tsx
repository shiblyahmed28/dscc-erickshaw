import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useDemoDates } from '@/shared/auth/useDemoDates'
import { ManufacturerSections } from '@/features/manufacturing/components/ManufacturerSections'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { todayIso } from '@/features/appointments/api/appointmentApi'
import { ChecklistPanel } from '@/features/checklists/components/ChecklistPanel'
import { openChecklistPdf } from '@/features/checklists/api/checklistApi'
import { Field, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import type { LicenceApp } from '@/features/licenceApps/api/licenceAppApi'
import { QuotaField } from '@/features/manufacturing/components/QuotaField'
import { parseQuota } from '@/features/manufacturing/quota'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { Input } from '@/shared/components/ui/input'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatDate, formatNumber, formatClock } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  CHOICES,
  type CommitteeRoundDetail,
  openMinutes,
  openRoundFile,
  useRound,
  useRoundActions,
  type VoteChoice,
} from '../api/committeeApi'

const box = 'grid gap-2 rounded-xl border border-line bg-surface p-4'

function Choices({
  name,
  legend,
  value,
  onChange,
}: {
  name: string
  legend: string
  value: VoteChoice | ''
  onChange: (v: VoteChoice) => void
}) {
  const { t } = useTranslation('committees')
  return (
    <fieldset className="m-0 flex flex-wrap gap-4 border-0 p-0">
      <legend className="text-sm">{legend}</legend>
      {CHOICES.map((c) => (
        <label key={c} className="flex min-h-11 items-center gap-2">
          <input type="radio" name={name} checked={value === c} onChange={() => onChange(c)} />
          {t(`choice.${c}`)}
        </label>
      ))}
    </fieldset>
  )
}

function Remarks({
  label,
  value,
  onChange,
}: {
  label: string
  value: string
  onChange: (v: string) => void
}) {
  return (
    <Field label={label}>
      {(id) => (
        <textarea
          id={id}
          rows={3}
          maxLength={1000}
          className="w-full rounded-md border border-line bg-surface p-2 text-ink"
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </Field>
  )
}

function VoteForm({ round }: { round: CommitteeRoundDetail }) {
  const { t } = useTranslation('committees')
  const apiError = useApiError()
  const { vote } = useRoundActions(round.id)
  const [choice, setChoice] = useState<VoteChoice | ''>(round.my_vote as VoteChoice | '')
  const [remarks, setRemarks] = useState(round.my_remarks)
  const needs = choice !== '' && choice !== 'APPROVE' && !remarks.trim()
  return (
    <form
      className={box}
      aria-label={t('vote.title')}
      onSubmit={(e) => {
        e.preventDefault()
        if (!choice) return
        vote.mutate(
          { choice, remarks },
          {
            onSuccess: () => toast.success(t('vote.saved')),
            onError: (err) => toast.error(apiError(err)),
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">{t('vote.title')}</h2>
      <Choices name="vote" legend={t('vote.choice')} value={choice} onChange={setChoice} />
      <Remarks label={t('vote.remarks')} value={remarks} onChange={setRemarks} />
      {needs ? <p className="m-0 text-sm text-muted">{t('vote.needsRemarks')}</p> : null}
      <Button
        type="submit"
        className="min-h-11 justify-self-start"
        disabled={!choice || needs || vote.isPending}
      >
        {round.my_vote ? t('vote.change') : t('vote.cast')}
      </Button>
    </form>
  )
}

function DecisionForm({ round }: { round: CommitteeRoundDetail }) {
  const { t } = useTranslation('committees')
  const lang = useLang()
  const apiError = useApiError()
  const { decide } = useRoundActions(round.id)
  const [decision, setDecision] = useState<VoteChoice | ''>('')
  const [remarks, setRemarks] = useState('')
  const [quota, setQuota] = useState('')
  const [asking, setAsking] = useState(false)
  const { met, needed, voted } = round.quorum
  // X5.2: the final approval of a manufacturer carries the model quota, and waits for the gates
  const approving = decision === 'APPROVE'
  const wantsQuota = round.needs_quota && approving
  const number = parseQuota(quota)
  const blocked = approving && round.blockers.length > 0
  return (
    <section className={box} aria-labelledby="committee-decision">
      <h2 id="committee-decision" className="m-0 text-base font-semibold">
        {t('decide.title')}
      </h2>
      {!met ? (
        <p className="m-0 text-sm text-muted">
          {t('decide.waiting', {
            needed: formatNumber(needed, lang),
            voted: formatNumber(voted, lang),
          })}
        </p>
      ) : null}
      <Choices
        name="decision"
        legend={t('decide.choice')}
        value={decision}
        onChange={setDecision}
      />
      {wantsQuota ? (
        <QuotaField
          label={t(
            round.review.model_change === 'QUOTA_INCREASE' ? 'decide.quotaAdd' : 'decide.quota',
          )}
          value={quota}
          onChange={setQuota}
        />
      ) : null}
      {round.blockers.length > 0 ? (
        <div role="status" className="grid gap-1 text-sm text-warn">
          <span>{t('decide.blocked')}</span>
          <ul className="m-0 pl-4">
            {round.blockers.map((b) => (
              <li key={b.gate}>{lang === 'bn' ? b.message_bn : b.message_en}</li>
            ))}
          </ul>
        </div>
      ) : null}
      <Remarks label={t('decide.remarks')} value={remarks} onChange={setRemarks} />
      <p className="m-0 text-sm text-muted">{t('decide.help')}</p>
      <Button
        className="min-h-11 justify-self-start"
        disabled={
          !met || !decision || blocked || (wantsQuota && number === null) || decide.isPending
        }
        onClick={() => setAsking(true)}
      >
        {t('decide.record')}
      </Button>
      <ConfirmDialog
        open={asking}
        title={t('decide.record')}
        description={
          decision
            ? [
                t('decide.confirm', { decision: t(`choice.${decision}`) }),
                wantsQuota && number !== null
                  ? t('decide.quotaConfirm', { quota: formatNumber(number, lang) })
                  : '',
              ].join(' ')
            : ''
        }
        onCancel={() => setAsking(false)}
        onConfirm={() => {
          setAsking(false)
          if (!decision) return
          decide.mutate(
            { decision, remarks, quota: wantsQuota ? number : null },
            {
              onSuccess: () => toast.success(t('saved')),
              onError: (err) => toast.error(apiError(err)),
            },
          )
        }}
      />
    </section>
  )
}

function Secretary({ round }: { round: CommitteeRoundDetail }) {
  const { t } = useTranslation('committees')
  const apiError = useApiError()
  const { visit, outcome, attach, close } = useRoundActions(round.id)
  const [date, setDate] = useState('')
  const [start, setStart] = useState('')
  const [location, setLocation] = useState('')
  const [reason, setReason] = useState('')
  const failed = (e: unknown) => toast.error(apiError(e))
  const ok = () => toast.success(t('saved'))
  const scheduled = round.visits.find((v) => v.status === 'SCHEDULED')
  const moving = scheduled !== undefined
  // from its day on, the member-secretary says whether the visit took place (X5.2)
  const demoDates = useDemoDates()
  const due = scheduled !== undefined && (demoDates || scheduled.date <= todayIso())
  return (
    <section className={box} aria-labelledby="committee-secretary">
      <h2 id="committee-secretary" className="m-0 text-base font-semibold">
        {t('secretary.title')}
      </h2>
      {round.can.visit ? (
        <form
          className="grid gap-3 sm:grid-cols-2"
          aria-label={t('secretary.visit')}
          onSubmit={(e) => {
            e.preventDefault()
            visit.mutate(
              { date, start_time: start || null, location, reason },
              { onSuccess: ok, onError: failed },
            )
          }}
        >
          <Field label={t('secretary.date')}>
            {(id) => (
              <Input
                id={id}
                type="date"
                min={demoDates ? undefined : todayIso()}
                className="min-h-11"
                value={date}
                onChange={(e) => setDate(e.target.value)}
              />
            )}
          </Field>
          <Field label={t('secretary.start')}>
            {(id) => (
              <Input
                id={id}
                type="time"
                className="min-h-11"
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            )}
          </Field>
          <TextField
            label={t('secretary.location')}
            value={location}
            maxLength={255}
            onChange={(e) => setLocation(e.target.value)}
          />
          {moving ? (
            <TextField
              label={t('secretary.reason')}
              value={reason}
              maxLength={300}
              onChange={(e) => setReason(e.target.value)}
            />
          ) : null}
          <Button type="submit" className="min-h-11 justify-self-start" disabled={!date}>
            {moving ? t('secretary.moveVisit') : t('secretary.visit')}
          </Button>
        </form>
      ) : null}
      {round.can.visit && due ? (
        <div className="flex flex-wrap gap-2">
          {(['DONE', 'MISSED'] as const).map((status) => (
            <Button
              key={status}
              variant="outline"
              className="min-h-11"
              disabled={outcome.isPending}
              onClick={() => outcome.mutate(status, { onSuccess: ok, onError: failed })}
            >
              {t(`secretary.outcome.${status}`)}
            </Button>
          ))}
        </div>
      ) : null}
      {round.status !== 'CLOSED' ? (
        <div className="grid gap-2">
          <span className="text-sm font-medium">{t('secretary.attach')}</span>
          <FileUpload
            purpose="COMMITTEE_FILE"
            onUploaded={(file) => attach.mutate(file.id, { onSuccess: ok, onError: failed })}
          />
        </div>
      ) : null}
      {round.status === 'DECIDED' ? (
        <Button
          variant="outline"
          className="min-h-11 justify-self-start"
          disabled={close.isPending}
          onClick={() => close.mutate(undefined, { onSuccess: ok, onError: failed })}
        >
          {t('secretary.close')}
        </Button>
      ) : null}
    </section>
  )
}

/** One round: the application (read only), the votes, and what my seat lets me do (X3.4). */
export default function CommitteeRoundPage() {
  const { t } = useTranslation('committees')
  const { t: tl } = useTranslation('licences')
  const { t: ta } = useTranslation('applications')
  const { t: tap } = useTranslation('appointments')
  const lang = useLang()
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useRound(id)
  const mayFill = useAccess().hasAny('checklist.fill')

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  const round = q.data
  const app = round.review
  const filling =
    mayFill && round.status === 'OPEN' && round.visits.some((v) => v.status === 'DONE')
  const failed = (e: unknown) => toast.error(apiError(e))
  const name = (bn: string, en: string) => (lang === 'bn' ? bn : en || bn)
  const pick = (v: unknown) => {
    const pair = v as { bn: string; en: string }
    return name(pair.bn, pair.en)
  }
  const person = app.applicant as Record<string, string> | null
  const documents = app.documents as unknown as {
    id: string
    key: string
    doc_type: string
    file_id: string | null
    file_name: string
  }[]
  const sections = Object.entries(app.sections as Record<string, Record<string, unknown>>)
  const quorum = round.quorum
  // X5.3: what a larger quota is asked for
  const company = app.company as LicenceApp['company']
  const target = company?.target
  const decided = round.status === 'DECIDED' || round.status === 'CLOSED'

  return (
    <div className="grid gap-4">
      <PageHeader
        title={app.application_no}
        subtitle={`${
          app.model_change
            ? tl(`manufacturer:apply.kind.${app.model_change}`)
            : ta(`type.${app.type}`)
        } · ${pick(app.state_label)}`}
      />
      <p className="m-0">
        <Link to="/committee" className="inline-block min-h-11 content-center underline">
          {t('round.back')}
        </Link>
      </p>
      <section className={box}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="m-0 text-base font-semibold">
            {round.committee
              ? name(round.committee.name_bn, round.committee.name_en)
              : t('round.waiting')}{' '}
            · {t(`roundPurpose.${round.purpose}`)} ·{' '}
            {t('round.number', { n: formatNumber(round.number, lang) })}
          </h2>
          <StatusChip variant={round.status === 'OPEN' ? 'warning' : 'neutral'}>
            {t(`status.${round.status}`)}
          </StatusChip>
        </div>
        <p className="m-0 text-sm text-muted">
          {t('round.quorum', {
            voted: formatNumber(quorum.voted, lang),
            members: formatNumber(quorum.members, lang),
            needed: formatNumber(quorum.needed, lang),
          })}
        </p>
        {round.decision ? (
          <p className="m-0">
            <strong>{t('inbox.decided', { decision: t(`choice.${round.decision}`) })}</strong>
            {round.decision_remarks ? ` · ${round.decision_remarks}` : ''}
          </p>
        ) : null}
        {round.quota ? (
          <p className="m-0">{t('round.quota', { quota: formatNumber(round.quota, lang) })}</p>
        ) : null}
        {decided ? (
          <Button
            variant="outline"
            className="min-h-11 justify-self-start"
            onClick={() => void openMinutes(round.id).catch(failed)}
          >
            {t('round.minutes')}
          </Button>
        ) : null}
      </section>

      <section className={box} aria-labelledby="committee-votes">
        <h2 id="committee-votes" className="m-0 text-base font-semibold">
          {t('round.votes')}
        </h2>
        <ul className="m-0 grid list-none gap-1 p-0">
          {round.members.map((m) => (
            <li key={m.user} className="border-t border-line py-1">
              <span className="font-medium">{name(m.name_bn, m.name_en)}</span> ·{' '}
              {m.role ? t(`seat.${m.role}`) : t('round.left')} ·{' '}
              {m.choice ? t(`choice.${m.choice}`) : t('inbox.notVoted')}
              {m.counted ? '' : ` (${t('round.notCounted')})`}
              {m.remarks ? <span className="block text-sm text-muted">{m.remarks}</span> : null}
            </li>
          ))}
        </ul>
      </section>

      {round.can.vote ? <VoteForm key={round.my_vote} round={round} /> : null}
      {round.can.decide ? <DecisionForm round={round} /> : null}
      {round.can.secretary ? <Secretary round={round} /> : null}

      {person ? (
        <section className={box}>
          <h2 className="m-0 text-base font-semibold">{tl('apps.review.applicant')}</h2>
          <dl className="m-0 grid gap-3 sm:grid-cols-2">
            {(
              [
                [tl('col.holder'), name(person.name_bn ?? '', person.name_en ?? '')],
                [tl('apps.review.nid'), person.nid],
                [tl('apps.review.mobile'), person.mobile],
                [tl('apps.review.email'), person.email],
                [tl('apps.review.address'), person.address],
              ] as const
            ).map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="m-0">{value || '—'}</dd>
              </div>
            ))}
          </dl>
        </section>
      ) : null}

      <section className={box}>
        <h2 className="m-0 text-base font-semibold">{tl('apps.review.form')}</h2>
        {company ? (
          <p className="m-0">
            {name(company.name_bn, company.name_en)} ·{' '}
            <span className="font-mono">{company.licence_no}</span>
          </p>
        ) : null}
        {target ? (
          <p className="m-0">
            {t('round.quotaIncrease', {
              model: pick(target.model),
              total: formatNumber(target.quota_total, lang),
              used: formatNumber(target.quota_used, lang),
            })}
          </p>
        ) : null}
        {sections.length === 0 ? (
          <p className="m-0 text-sm text-muted">{tl('apps.review.noForm')}</p>
        ) : app.type === 'MANUFACTURER_LICENCE' || app.model_change ? (
          <ManufacturerSections
            sections={app.sections as Record<string, Record<string, unknown>>}
          />
        ) : (
          sections.map(([section, fields]) => (
            <div key={section} className="grid gap-1">
              <h3 className="m-0 text-sm font-semibold">{section}</h3>
              <dl className="m-0 grid gap-2 sm:grid-cols-2">
                {Object.entries(fields).map(([k, v]) => (
                  <div key={k}>
                    <dt className="text-xs text-muted">{k}</dt>
                    <dd className="m-0">{typeof v === 'object' ? JSON.stringify(v) : String(v)}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))
        )}
      </section>

      <section className={box}>
        <h2 className="m-0 text-base font-semibold">{tl('apps.review.documents')}</h2>
        {documents.length === 0 ? (
          <p className="m-0 text-sm text-muted">{tl('apps.review.noDocuments')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-1 p-0">
            {documents.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  {d.key ? tl(`apps.docs.${d.key}`) : d.doc_type} · {d.file_name}
                </span>
                {d.file_id ? (
                  <Button
                    variant="outline"
                    className="min-h-11"
                    onClick={() => void openRoundFile(d.file_id ?? '').catch(failed)}
                  >
                    {tl('apps.review.openFile')}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className={box}>
        <h2 className="m-0 text-base font-semibold">{t('round.visits')}</h2>
        {round.visits.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('round.noVisit')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-1 p-0">
            {round.visits.map((v) => (
              <li key={v.id}>
                {formatDate(v.date, lang)} {v.start_time ? formatClock(v.start_time, lang) : ''}{' '}
                {v.location ? `· ${v.location} ` : ''}· {tap(`status.${v.status}`)}
              </li>
            ))}
          </ul>
        )}
        {/* the approval waits for the signed checklists: they are filled from here too */}
        {filling ? <ChecklistPanel applicationId={round.application.id} /> : null}
        <Can perm="page.checklists">
          <ul className="m-0 grid list-none gap-1 p-0">
            {(filling ? [] : round.checklists).map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-2">
                <Link
                  to={`/checklists/runs/${c.id}`}
                  className="inline-block min-h-11 content-center underline"
                >
                  {tap(`checklist.kind.${c.kind}`)} · {tap(`checklist.status.${c.status}`)}
                  {c.result ? ` · ${tap(`checklist.result.${c.result}`)}` : ''}
                </Link>
                {c.status === 'SIGNED' ? (
                  <Button
                    variant="outline"
                    className="min-h-11"
                    onClick={() => void openChecklistPdf(c.id).catch(failed)}
                  >
                    {tl('pdf')}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        </Can>
      </section>

      {round.attachments.length > 0 ? (
        <section className={box}>
          <h2 className="m-0 text-base font-semibold">{t('round.attachments')}</h2>
          <ul className="m-0 grid list-none gap-1 p-0">
            {round.attachments.map((a) => (
              <li key={a.id}>
                <Button
                  variant="outline"
                  className="min-h-11"
                  onClick={() => void openRoundFile(a.file_id).catch(failed)}
                >
                  {a.name}
                </Button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  )
}
