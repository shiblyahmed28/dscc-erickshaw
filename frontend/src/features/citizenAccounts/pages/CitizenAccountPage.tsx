import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/shared/components/ui/tabs'
import { formatDate, formatDateTime, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { TemporaryPasswordDialog } from '@/features/iam/components/TemporaryPasswordDialog'
import {
  useAccount,
  useEditLogin,
  useEditProfile,
  useLock,
  useLogoutAll,
  useRelink,
  useResetLink,
  useTemporaryPassword,
  useUnlock,
  type AccountDetail,
} from '../api/citizenAccountsApi'
import {
  EditLoginDialog,
  EditProfileDialog,
  RelinkDialog,
  ResetLinkDialog,
} from '../components/AccountDialogs'
import { AccountTabs } from '../components/AccountTabs'

type Dialog =
  'profile' | 'login' | 'reset' | 'lock' | 'unlock' | 'logout' | 'temp' | 'relink' | null

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-0.5 sm:grid-cols-[12rem_1fr]">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="m-0 break-words">{children || '—'}</dd>
    </div>
  )
}

/** The identity tab: the account (what the citizen signs in with) and the person behind it, with
 * the NID, mobile and address in full (ADR-X01: no masking for staff). */
function IdentityTab({ account }: { account: AccountDetail }) {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const yes = (v: boolean) => t(v ? 'citizenAccounts.yes' : 'citizenAccounts.no')
  const p = account.person
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <section className="grid content-start gap-3 rounded-xl border border-line bg-surface p-4">
        <h3 className="m-0 text-base">{t('citizenAccounts.identity.account')}</h3>
        <dl className="m-0 grid gap-2">
          <Row label={t('citizenAccounts.identity.username')}>{account.username}</Row>
          <Row label={t('citizenAccounts.identity.email')}>{account.email}</Row>
          <Row label={t('citizenAccounts.identity.mobile')}>{account.mobile}</Row>
          <Row label={t('citizenAccounts.identity.emailVerified')}>
            {yes(account.email_verified)}
          </Row>
          <Row label={t('citizenAccounts.identity.mobileVerified')}>
            {yes(account.mobile_verified)}
          </Row>
          {account.verified_by_officer ? (
            <Row label={t('citizenAccounts.identity.verifiedBy')}>
              {account.verified_by_officer.by} ·{' '}
              {formatDateTime(account.verified_by_officer.at, lang)}
            </Row>
          ) : null}
          <Row label={t('citizenAccounts.identity.created')}>
            {formatDateTime(account.created_at, lang)}
          </Row>
          <Row label={t('citizenAccounts.identity.lastLogin')}>
            {account.last_login
              ? formatDateTime(account.last_login, lang)
              : t('citizenAccounts.never')}
          </Row>
          <Row label={t('citizenAccounts.identity.source')}>
            {t(`citizenAccounts.source.${account.source}`)}
          </Row>
          <Row label={t('citizenAccounts.identity.keycloak')}>
            {!account.keycloak.linked
              ? t('citizenAccounts.identity.kcNone')
              : !account.keycloak.available
                ? t('citizenAccounts.identity.kcDown')
                : t(
                    account.keycloak.enabled
                      ? 'citizenAccounts.identity.kcEnabled'
                      : 'citizenAccounts.identity.kcDisabled',
                  )}
          </Row>
        </dl>
      </section>
      <section className="grid content-start gap-3 rounded-xl border border-line bg-surface p-4">
        <h3 className="m-0 text-base">{t('citizenAccounts.identity.person')}</h3>
        {p ? (
          <dl className="m-0 grid gap-2">
            {p.photo_url ? (
              <img
                src={p.photo_url}
                alt={t('citizenAccounts.identity.photo')}
                className="h-24 w-24 rounded-md object-cover"
              />
            ) : null}
            <Row label={t('citizenAccounts.identity.nameBn')}>{p.name_bn}</Row>
            <Row label={t('citizenAccounts.identity.nameEn')}>{p.name_en}</Row>
            <Row label={t('citizenAccounts.identity.nid')}>{p.nid}</Row>
            <Row label={t('citizenAccounts.identity.dob')}>
              {p.date_of_birth ? formatDate(p.date_of_birth, lang) : ''}
            </Row>
            <Row label={t('citizenAccounts.identity.address')}>{p.present_address}</Row>
            <Row label={t('citizenAccounts.identity.linkVerified')}>{yes(p.link_verified)}</Row>
            <Row label={t('citizenAccounts.identity.person')}>
              <Link to={`/persons/${p.id}`}>{t('citizenAccounts.identity.openPerson')}</Link>
            </Row>
          </dl>
        ) : (
          <p className="m-0 text-muted">{t('citizenAccounts.identity.noPerson')}</p>
        )}
      </section>
    </div>
  )
}

export default function CitizenAccountPage() {
  const { t } = useTranslation('iam')
  const lang = useLang()
  const apiError = useApiError()
  const { id = '' } = useParams()
  const q = useAccount(id)
  const [dialog, setDialog] = useState<Dialog>(null)
  const [password, setPassword] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  const editProfile = useEditProfile(id)
  const editLogin = useEditLogin(id)
  const reset = useResetLink(id)
  const temp = useTemporaryPassword(id)
  const lock = useLock(id)
  const unlock = useUnlock(id)
  const logout = useLogoutAll(id)
  const relink = useRelink(id)

  if (q.isLoading) return <LoadingState />
  if (q.isError) {
    const notFound = q.error instanceof ApiError && q.error.status === 404
    return <ErrorState message={notFound ? t('citizenAccounts.notFound') : apiError(q.error)} />
  }
  const account = q.data
  if (!account) return null

  const name =
    pickLang(account as unknown as Record<string, unknown>, 'name', lang) || account.mobile
  const close = () => {
    setDialog(null)
    setMessage(null)
  }
  const show = (d: Dialog) => {
    setMessage(null)
    setDialog(d)
  }
  const done = (key: string) => {
    close()
    toast.success(t(key))
  }
  const fail = (e: unknown) => {
    close()
    setMessage(apiError(e))
  }
  // a form with typed values stays open and says what is wrong, so nothing is typed twice (B-141)
  const refuse = (e: unknown) => setMessage(apiError(e))

  return (
    <div className="grid gap-4">
      <PageHeader
        title={name}
        subtitle={account.mobile || account.email}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip variant={account.is_active ? 'good' : 'critical'}>
              {t(
                account.is_active
                  ? 'citizenAccounts.status.active'
                  : 'citizenAccounts.status.locked',
              )}
            </StatusChip>
            <Can perm="citizen_account.edit_profile">
              <Button variant="outline" onClick={() => show('profile')}>
                {t('citizenAccounts.actions.editProfile')}
              </Button>
            </Can>
            <Can perm="citizen_account.edit_login">
              <Button variant="outline" onClick={() => show('login')}>
                {t('citizenAccounts.actions.editLogin')}
              </Button>
            </Can>
            <Can perm="citizen_account.reset_password">
              <Button variant="outline" onClick={() => show('reset')}>
                {t('citizenAccounts.actions.resetLink')}
              </Button>
            </Can>
            <Can perm="citizen_account.set_password">
              <Button variant="outline" onClick={() => show('temp')}>
                {t('citizenAccounts.actions.tempPassword')}
              </Button>
            </Can>
            <Can perm="citizen_account.logout">
              <Button variant="outline" onClick={() => show('logout')}>
                {t('citizenAccounts.actions.logout')}
              </Button>
            </Can>
            <Can perm="citizen_account.relink">
              <Button variant="outline" onClick={() => show('relink')}>
                {t('citizenAccounts.actions.relink')}
              </Button>
            </Can>
            <Can perm="citizen_account.lock">
              <Button
                variant={account.is_active ? 'destructive' : 'default'}
                onClick={() => show(account.is_active ? 'lock' : 'unlock')}
              >
                {t(
                  account.is_active
                    ? 'citizenAccounts.actions.lock'
                    : 'citizenAccounts.actions.unlock',
                )}
              </Button>
            </Can>
          </div>
        }
      />
      {message && dialog === null ? (
        <p role="alert" className="m-0 rounded-md border border-bad p-3 text-bad">
          {message}
        </p>
      ) : null}
      <Tabs defaultValue="identity">
        <TabsList className="h-auto max-w-full flex-wrap justify-start">
          <TabsTrigger value="identity">{t('citizenAccounts.tabs.identity')}</TabsTrigger>
          <TabsTrigger value="applications">{t('citizenAccounts.tabs.applications')}</TabsTrigger>
          <TabsTrigger value="assets">{t('citizenAccounts.tabs.assets')}</TabsTrigger>
          <TabsTrigger value="payments">{t('citizenAccounts.tabs.payments')}</TabsTrigger>
          <TabsTrigger value="cases">{t('citizenAccounts.tabs.cases')}</TabsTrigger>
          <TabsTrigger value="notifications">{t('citizenAccounts.tabs.notifications')}</TabsTrigger>
          <TabsTrigger value="history">{t('citizenAccounts.tabs.history')}</TabsTrigger>
        </TabsList>
        <TabsContent value="identity" className="pt-3">
          <IdentityTab account={account} />
        </TabsContent>
        <AccountTabs account={account} />
      </Tabs>

      {dialog === 'profile' ? (
        <EditProfileDialog
          account={account}
          open
          error={message}
          onCancel={close}
          onSave={(body) =>
            editProfile.mutate(body, {
              onSuccess: () => done('citizenAccounts.done.profile'),
              onError: refuse,
            })
          }
        />
      ) : null}
      {dialog === 'login' ? (
        <EditLoginDialog
          account={account}
          open
          error={message}
          onCancel={close}
          onSave={(body) =>
            editLogin.mutate(body, {
              onSuccess: () => done('citizenAccounts.done.login'),
              onError: refuse,
            })
          }
        />
      ) : null}
      {dialog === 'reset' ? (
        <ResetLinkDialog
          account={account}
          open
          onCancel={close}
          onSend={(channel) =>
            reset.mutate(
              { channel },
              { onSuccess: () => done('citizenAccounts.done.reset'), onError: fail },
            )
          }
        />
      ) : null}
      {dialog === 'relink' ? (
        <RelinkDialog
          open
          error={message}
          onCancel={close}
          onRelink={(person_id, reason) =>
            relink.mutate(
              { person_id, reason },
              { onSuccess: () => done('citizenAccounts.done.relink'), onError: refuse },
            )
          }
        />
      ) : null}
      <ConfirmDialog
        open={dialog === 'lock'}
        title={t('citizenAccounts.lock.title')}
        description={t('citizenAccounts.lock.body')}
        confirmLabel={t('citizenAccounts.actions.lock')}
        destructive
        requireReason
        onCancel={close}
        onConfirm={(reason) =>
          lock.mutate(
            { reason },
            { onSuccess: () => done('citizenAccounts.done.lock'), onError: fail },
          )
        }
      />
      <ConfirmDialog
        open={dialog === 'unlock'}
        title={t('citizenAccounts.unlock.title')}
        description={t('citizenAccounts.unlock.body')}
        confirmLabel={t('citizenAccounts.actions.unlock')}
        requireReason
        onCancel={close}
        onConfirm={(reason) =>
          unlock.mutate(
            { reason },
            { onSuccess: () => done('citizenAccounts.done.unlock'), onError: fail },
          )
        }
      />
      <ConfirmDialog
        open={dialog === 'logout'}
        title={t('citizenAccounts.logout.title')}
        description={t('citizenAccounts.logout.body')}
        confirmLabel={t('citizenAccounts.actions.logout')}
        onCancel={close}
        onConfirm={() =>
          logout.mutate(undefined, {
            onSuccess: () => done('citizenAccounts.done.logout'),
            onError: fail,
          })
        }
      />
      <ConfirmDialog
        open={dialog === 'temp'}
        title={t('citizenAccounts.temp.title')}
        description={t('citizenAccounts.temp.body')}
        confirmLabel={t('citizenAccounts.temp.confirm')}
        destructive
        onCancel={close}
        onConfirm={() =>
          temp.mutate(undefined, {
            onSuccess: (r) => {
              close()
              setPassword(r.temporary_password)
            },
            onError: fail,
          })
        }
      />
      <TemporaryPasswordDialog password={password} onClose={() => setPassword(null)} />
    </div>
  )
}
