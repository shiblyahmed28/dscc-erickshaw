import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router'
import { toast } from 'sonner'
import { ApiError } from '@/shared/api/errors'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { formatDate, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useAddAssignment,
  useEndAssignment,
  useOffices,
  useResendSetup,
  useResetPassword,
  useRoles,
  useSetActive,
  useUpdateUser,
  useUser,
} from '@/features/iam/api/iamApi'
import { useStaffProfile, useUpdateProfile } from '@/features/staffProfile/api/staffProfileApi'
import { PhotoSection } from '@/features/staffProfile/components/PhotoSection'
import { PostingsTab } from '@/features/staffProfile/components/PostingsTab'
import { SignatureTab } from '@/features/staffProfile/components/SignatureTab'
import { StaffProfileForm } from '@/features/staffProfile/components/StaffProfileForm'
import { AssignmentEditor } from '@/features/iam/components/AssignmentEditor'
import { LoginEventsTable } from '@/features/iam/components/LoginEventsTable'
import { TemporaryPasswordDialog } from '@/features/iam/components/TemporaryPasswordDialog'
import { UserForm } from '@/features/iam/components/UserForm'
import { ScopeLabel } from '@/features/iam/components/ScopePicker'
import {
  assignmentBody,
  assignmentError,
  EMPTY_ASSIGNMENT,
  type Assignment,
  type AssignmentDraft,
} from '@/features/iam/types'

const STATUS_VARIANT = { ACTIVE: 'good', ENDED: 'neutral', FUTURE: 'warning' } as const

/** The staff-profile tabs (R2.1): profile, postings, signature. Editing needs
 * ``staff.manage_profiles``; the server enforces it. */
function StaffTabs({
  userId,
  part,
}: {
  userId: string
  part: 'profile' | 'postings' | 'signature'
}) {
  const { t } = useTranslation('iam')
  const apiError = useApiError()
  const q = useStaffProfile(userId)
  const update = useUpdateProfile(userId)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data) return <ErrorState message={apiError(q.error)} />
  if (part === 'postings') return <PostingsTab profile={q.data} userId={userId} />
  if (part === 'signature') return <SignatureTab profile={q.data} userId={userId} />
  return (
    <div className="grid gap-4">
      <PhotoSection profile={q.data} userId={userId} />
      <StaffProfileForm
        key={q.dataUpdatedAt}
        profile={q.data}
        admin
        busy={update.isPending}
        error={update.error ? apiError(update.error) : null}
        onSubmit={(changes) =>
          update.mutate(changes, { onSuccess: () => toast.success(t('staff.saved')) })
        }
      />
    </div>
  )
}

export default function UserDetailPage() {
  const { id } = useParams<{ id: string }>()
  const { t } = useTranslation('iam')
  const { t: tc } = useTranslation('common')
  const lang = useLang()
  const apiError = useApiError()
  const userQ = useUser(id)
  const roles = useRoles()
  const offices = useOffices()
  const userId = id ?? ''
  const update = useUpdateUser(userId)
  const setActive = useSetActive(userId)
  const reset = useResetPassword(userId)
  const resend = useResendSetup(userId)
  const addRole = useAddAssignment(userId)
  const endRole = useEndAssignment(userId)

  const [editing, setEditing] = useState(false)
  const [confirm, setConfirm] = useState<'disable' | 'enable' | null>(null)
  const [resetOpen, setResetOpen] = useState(false)
  const [password, setPassword] = useState<string | null>(null)
  const [ending, setEnding] = useState<Assignment | null>(null)
  const [adding, setAdding] = useState<AssignmentDraft | null>(null)
  const [addErrors, setAddErrors] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  if (userQ.isLoading) return <LoadingState />
  if (userQ.isError) {
    const notFound = userQ.error instanceof ApiError && userQ.error.status === 404
    return <ErrorState message={notFound ? t('detail.notFound') : apiError(userQ.error)} />
  }
  const user = userQ.data
  if (!user) return null
  const name = pickLang(user as unknown as Record<string, unknown>, 'full_name', lang) || user.email
  const fail = (e: unknown) => setMessage(apiError(e))
  const ok = (key: string) => {
    setMessage(null)
    toast.success(t(key))
  }

  return (
    <div className="grid gap-4">
      <PageHeader
        title={name}
        subtitle={user.email}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip variant={user.is_active ? 'good' : 'critical'}>
              {t(user.is_active ? 'status.active' : 'status.inactive')}
            </StatusChip>
            <Can perm="user.manage">
              <Button variant="outline" onClick={() => setEditing(true)}>
                {t('detail.edit')}
              </Button>
              <Button
                variant={user.is_active ? 'destructive' : 'default'}
                onClick={() => setConfirm(user.is_active ? 'disable' : 'enable')}
              >
                {t(user.is_active ? 'detail.disable' : 'detail.enable')}
              </Button>
            </Can>
            <Can perm="user.reset_password">
              <Button variant="outline" onClick={() => setResetOpen(true)}>
                {t('detail.reset')}
              </Button>
              <Button
                variant="outline"
                disabled={resend.isPending}
                onClick={() =>
                  resend.mutate(undefined, {
                    onSuccess: () => ok('detail.resendDone'),
                    onError: fail,
                  })
                }
              >
                {t('detail.resend')}
              </Button>
            </Can>
          </div>
        }
      />
      {message ? (
        <p role="alert" className="m-0 rounded-md border border-bad p-3 text-bad">
          {message}
        </p>
      ) : null}

      <Tabs defaultValue="profile">
        <TabsList>
          <TabsTrigger value="profile">{t('detail.profile')}</TabsTrigger>
          <Can perm="staff.manage_profiles">
            <TabsTrigger value="staff">{t('staff.tabProfile')}</TabsTrigger>
            <TabsTrigger value="postings">{t('staff.tabPostings')}</TabsTrigger>
          </Can>
          <Can perm="staff.manage_profiles">
            <TabsTrigger value="signature">{t('staff.tabSignature')}</TabsTrigger>
          </Can>
          <TabsTrigger value="logins">{t('detail.logins')}</TabsTrigger>
        </TabsList>
        <TabsContent value="profile" className="grid gap-4 pt-3">
          <dl className="m-0 grid gap-x-6 gap-y-2 rounded-xl border border-line bg-surface p-4 sm:grid-cols-2">
            {(
              [
                ['form.phone', user.phone],
                ['form.jobRole', user.job_role],
                [
                  'form.designationBn',
                  pickLang(user as unknown as Record<string, unknown>, 'designation', lang),
                ],
                [
                  'form.office',
                  user.posting_office
                    ? pickLang(
                        user.posting_office as unknown as Record<string, unknown>,
                        'name',
                        lang,
                      )
                    : '—',
                ],
              ] as const
            ).map(([label, value]) => (
              <div key={label}>
                <dt className="text-[12.5px] text-muted">{t(label)}</dt>
                <dd className="m-0">{value || '—'}</dd>
              </div>
            ))}
          </dl>

          <section className="grid gap-3">
            <div className="flex items-center justify-between">
              <h3 className="m-0 text-base font-semibold">{t('detail.assignments')}</h3>
              <Can perm="user.manage">
                <Button
                  variant="outline"
                  onClick={() => {
                    setAddErrors(false)
                    setAdding({ ...EMPTY_ASSIGNMENT })
                  }}
                >
                  {t('detail.addRole')}
                </Button>
              </Can>
            </div>
            {user.roles.length === 0 ? (
              <p className="m-0 text-sm text-muted">{t('detail.noAssignments')}</p>
            ) : (
              <ul className="m-0 grid list-none gap-2 p-0">
                {user.roles.map((a) => (
                  <li
                    key={a.id}
                    className="flex flex-wrap items-center gap-3 rounded-lg border border-line bg-surface p-3"
                  >
                    <span className="font-semibold">
                      {pickLang(a.role as unknown as Record<string, unknown>, 'name', lang)}
                    </span>
                    <span>
                      <ScopeLabel scopeType={a.scope_type} scopeIds={a.scope_ids} />
                    </span>
                    <span className="text-sm text-muted">
                      {a.valid_from ? formatDate(a.valid_from, lang) : '…'} –{' '}
                      {a.valid_to ? formatDate(a.valid_to, lang) : '…'}
                    </span>
                    <StatusChip variant={STATUS_VARIANT[a.status]}>
                      {t(`assignmentStatus.${a.status}`)}
                    </StatusChip>
                    {a.status !== 'ENDED' ? (
                      <Can perm="user.manage">
                        <Button variant="ghost" size="sm" onClick={() => setEnding(a)}>
                          {t('detail.endRole')}
                        </Button>
                      </Can>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </TabsContent>
        <TabsContent value="staff" className="pt-3">
          <StaffTabs userId={user.id} part="profile" />
        </TabsContent>
        <TabsContent value="postings" className="pt-3">
          <StaffTabs userId={user.id} part="postings" />
        </TabsContent>
        <TabsContent value="signature" className="pt-3">
          <StaffTabs userId={user.id} part="signature" />
        </TabsContent>
        <TabsContent value="logins" className="pt-3">
          <LoginEventsTable userId={user.id} />
        </TabsContent>
      </Tabs>

      <Dialog open={editing} onOpenChange={(o) => !o && setEditing(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('detail.editTitle')}</DialogTitle>
            <DialogDescription className="sr-only">{t('detail.editTitle')}</DialogDescription>
          </DialogHeader>
          <UserForm
            mode="edit"
            roles={roles.data ?? []}
            offices={offices.data ?? []}
            busy={update.isPending}
            defaults={{
              full_name_bn: user.full_name_bn,
              full_name_en: user.full_name_en,
              phone: user.phone,
              job_role: user.job_role,
              designation_bn: user.designation_bn,
              designation_en: user.designation_en,
              rank_bn: user.rank_bn,
              rank_en: user.rank_en,
              posting_office_id: user.posting_office?.id ?? '',
            }}
            onCancel={() => setEditing(false)}
            onSubmitEdit={(body) =>
              update.mutate(body, {
                onSuccess: () => {
                  setEditing(false)
                  ok('detail.saved')
                },
                onError: fail,
              })
            }
          />
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={confirm === 'disable'}
        title={t('detail.disableTitle')}
        description={t('detail.disableBody')}
        requireReason
        destructive
        confirmLabel={t('detail.disable')}
        onCancel={() => setConfirm(null)}
        onConfirm={(reason) => {
          setConfirm(null)
          setActive.mutate(
            { active: false, reason },
            { onSuccess: () => ok('detail.disabled'), onError: fail },
          )
        }}
      />
      <ConfirmDialog
        open={confirm === 'enable'}
        title={t('detail.enableTitle')}
        description={t('detail.enableBody')}
        confirmLabel={t('detail.enable')}
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          setConfirm(null)
          setActive.mutate(
            { active: true, reason: '' },
            { onSuccess: () => ok('detail.enabled'), onError: fail },
          )
        }}
      />
      <ConfirmDialog
        open={ending !== null}
        title={t('detail.endTitle')}
        description={t('detail.endBody')}
        destructive
        confirmLabel={t('detail.endRole')}
        onCancel={() => setEnding(null)}
        onConfirm={() => {
          const target = ending
          setEnding(null)
          if (target)
            endRole.mutate(target.id, { onSuccess: () => ok('detail.saved'), onError: fail })
        }}
      />

      <Dialog open={resetOpen} onOpenChange={(o) => !o && setResetOpen(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('detail.resetTitle')}</DialogTitle>
            <DialogDescription>{t('detail.resetBody')}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              disabled={reset.isPending}
              onClick={() =>
                reset.mutate('email_link', {
                  onSuccess: () => {
                    setResetOpen(false)
                    ok('detail.resetDone')
                  },
                  onError: fail,
                })
              }
            >
              {t('detail.resetEmail')}
            </Button>
            <Button
              disabled={reset.isPending}
              onClick={() =>
                reset.mutate('temporary', {
                  onSuccess: (r) => {
                    setResetOpen(false)
                    setPassword(r.temporary_password)
                  },
                  onError: fail,
                })
              }
            >
              {t('detail.resetTemporary')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <TemporaryPasswordDialog password={password} onClose={() => setPassword(null)} />

      <Dialog open={adding !== null} onOpenChange={(o) => !o && setAdding(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('detail.addRole')}</DialogTitle>
            <DialogDescription className="sr-only">{t('detail.addRole')}</DialogDescription>
          </DialogHeader>
          {adding ? (
            <AssignmentEditor
              value={adding}
              roles={roles.data ?? []}
              offices={offices.data ?? []}
              showErrors={addErrors}
              onChange={setAdding}
            />
          ) : null}
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAdding(null)}>
              {tc('action.cancel')}
            </Button>
            <Button
              disabled={addRole.isPending}
              onClick={() => {
                if (!adding) return
                setAddErrors(true)
                if (assignmentError(adding)) return
                addRole.mutate(assignmentBody(adding), {
                  onSuccess: () => {
                    setAdding(null)
                    ok('detail.saved')
                  },
                  onError: fail,
                })
              }}
            >
              {t('form.save')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
