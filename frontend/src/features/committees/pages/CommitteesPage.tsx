import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import {
  type Committee,
  type CommitteeCandidate,
  type CommitteePurpose,
  PURPOSES,
  SEAT_ROLES,
  type SeatRole,
  useCandidates,
  useCommitteeActions,
  useCommittees,
} from '../api/committeeApi'

function AddCommittee() {
  const { t } = useTranslation('committees')
  const apiError = useApiError()
  const { create } = useCommitteeActions()
  const [nameBn, setNameBn] = useState('')
  const [nameEn, setNameEn] = useState('')
  const [purpose, setPurpose] = useState<CommitteePurpose>('MANUFACTURER')
  return (
    <form
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      aria-label={t('admin.add')}
      onSubmit={(e) => {
        e.preventDefault()
        create.mutate(
          { name_bn: nameBn, name_en: nameEn, purpose },
          {
            onSuccess: () => {
              toast.success(t('saved'))
              setNameBn('')
              setNameEn('')
            },
            onError: (err) => toast.error(apiError(err)),
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">{t('admin.add')}</h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label={t('admin.nameBn')}
          value={nameBn}
          onChange={(e) => setNameBn(e.target.value)}
        />
        <TextField
          label={t('admin.nameEn')}
          value={nameEn}
          onChange={(e) => setNameEn(e.target.value)}
        />
        <Field label={t('admin.purpose')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={purpose}
              onChange={(e) => setPurpose(e.target.value as CommitteePurpose)}
            >
              {PURPOSES.map((p) => (
                <option key={p} value={p}>
                  {t(`committeePurpose.${p}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
      </div>
      <Button
        type="submit"
        className="min-h-11 justify-self-start"
        disabled={!nameBn || !nameEn || create.isPending}
      >
        {t('admin.add')}
      </Button>
    </form>
  )
}

function Seats({ committee, people }: { committee: Committee; people: CommitteeCandidate[] }) {
  const { t } = useTranslation('committees')
  const apiError = useApiError()
  const { addMember, endMember } = useCommitteeActions()
  const [user, setUser] = useState('')
  const [role, setRole] = useState<SeatRole>('MEMBER')
  const [ending, setEnding] = useState<Committee['members'][number] | null>(null)
  const failed = (e: unknown) => toast.error(apiError(e))
  const seated = new Set(committee.members.map((m) => m.user_id))
  const fits = people.filter(
    (p) =>
      !seated.has(p.id) &&
      (role !== 'CHAIR' || p.can_chair) &&
      (role !== 'SECRETARY' || p.can_be_secretary),
  )
  return (
    <div className="grid gap-3">
      {committee.members.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('admin.noMembers')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {committee.members.map((m) => (
            <li
              key={m.id}
              className="flex flex-wrap items-center justify-between gap-2 border-t border-line py-1"
            >
              <span>
                <span className="font-medium">{m.name}</span> · {t(`seat.${m.role}`)}
                <span className="block text-xs text-muted">
                  {m.email} · {t(`orgKind.${m.organisation_kind}`)}
                </span>
              </span>
              <Button
                variant="outline"
                className="min-h-11"
                disabled={endMember.isPending}
                onClick={() => setEnding(m)}
              >
                {t('admin.endSeat')}
              </Button>
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={ending !== null}
        title={t('admin.endSeatTitle', { name: ending?.name ?? '' })}
        description={t('admin.endSeatHelp')}
        confirmLabel={t('admin.endSeat')}
        destructive
        onConfirm={() => {
          if (ending) endMember.mutate({ id: committee.id, seat: ending.id }, { onError: failed })
          setEnding(null)
        }}
        onCancel={() => setEnding(null)}
      />
      {committee.is_active ? (
        <form
          className="grid gap-3 sm:grid-cols-3 sm:items-end"
          aria-label={t('admin.addMember')}
          onSubmit={(e) => {
            e.preventDefault()
            addMember.mutate(
              { id: committee.id, user, role },
              {
                onSuccess: () => {
                  toast.success(t('saved'))
                  setUser('')
                },
                onError: failed,
              },
            )
          }}
        >
          <Field label={t('admin.seat')}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={role}
                onChange={(e) => {
                  setRole(e.target.value as SeatRole)
                  setUser('')
                }}
              >
                {SEAT_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {t(`seat.${r}`)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label={t('admin.person')} hint={fits.length === 0 ? t('admin.nobody') : undefined}>
            {(id) => (
              <select
                id={id}
                className={selectClass}
                value={user}
                onChange={(e) => setUser(e.target.value)}
              >
                <option value="">{t('pick')}</option>
                {fits.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} · {p.email}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Button type="submit" className="min-h-11" disabled={!user || addMember.isPending}>
            {t('admin.addMember')}
          </Button>
        </form>
      ) : null}
    </div>
  )
}

/** Administration → Committees: form committees and fill their seats (X3.4). */
export default function CommitteesPage() {
  const { t } = useTranslation('committees')
  const lang = useLang()
  const apiError = useApiError()
  const q = useCommittees()
  const people = useCandidates()
  const { update } = useCommitteeActions()
  const [retiring, setRetiring] = useState<Committee | null>(null)
  const setActive = (c: Committee, is_active: boolean) =>
    update.mutate({ id: c.id, is_active }, { onError: (e) => toast.error(apiError(e)) })

  if (q.isLoading) return <LoadingState />
  if (q.isError) return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />

  return (
    <div className="grid gap-4">
      <PageHeader title={t('admin.title')} subtitle={t('admin.help')} />
      <AddCommittee />
      {(q.data ?? []).length === 0 ? (
        <EmptyState title={t('admin.none')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0">
          {(q.data ?? []).map((c) => (
            <li key={c.id} className="grid gap-3 rounded-xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  <span className="font-semibold">{lang === 'bn' ? c.name_bn : c.name_en}</span>
                  <span className="block text-sm text-muted">
                    {t(`committeePurpose.${c.purpose}`)} ·{' '}
                    {c.is_active ? t('admin.active') : t('admin.inactive')}
                  </span>
                </span>
                <Button
                  variant="outline"
                  className="min-h-11"
                  disabled={update.isPending}
                  onClick={() => (c.is_active ? setRetiring(c) : setActive(c, true))}
                >
                  {c.is_active ? t('admin.retire') : t('admin.restore')}
                </Button>
              </div>
              <Seats committee={c} people={people.data ?? []} />
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={retiring !== null}
        title={t('admin.retire')}
        description={t('admin.retireHelp')}
        destructive
        onCancel={() => setRetiring(null)}
        onConfirm={() => {
          if (retiring) setActive(retiring, false)
          setRetiring(null)
        }}
      />
    </div>
  )
}
