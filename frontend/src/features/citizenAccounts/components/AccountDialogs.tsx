import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { TextField } from '@/features/iam/components/fields'
import { usePersonList } from '@/features/person/api/personApi'
import {
  looksLikeNid,
  type AccountDetail,
  type EditLoginBody,
  type EditProfileBody,
} from '../api/citizenAccountsApi'

/** Change the name, the address and the date of birth. Empty fields are left as they are. */
export function EditProfileDialog({
  account,
  open,
  error,
  onCancel,
  onSave,
}: {
  account: AccountDetail
  open: boolean
  error: string | null
  onCancel: () => void
  onSave: (body: EditProfileBody) => void
}) {
  const { t } = useTranslation('iam')
  const [name_bn, setBn] = useState(account.name_bn)
  const [name_en, setEn] = useState(account.name_en)
  const [present_address, setAddress] = useState(account.person?.present_address ?? '')
  const [date_of_birth, setDob] = useState(account.person?.date_of_birth ?? '')
  const nidDob = account.person?.nid_verify_status.endsWith('VERIFIED') ?? false
  return (
    <ConfirmDialog
      open={open}
      error={error}
      title={t('citizenAccounts.edit.title')}
      description={t('citizenAccounts.edit.body')}
      confirmLabel={t('citizenAccounts.edit.save')}
      onCancel={onCancel}
      onConfirm={() => {
        const body: EditProfileBody = {}
        if (name_bn.trim() && name_bn !== account.name_bn) body.name_bn = name_bn.trim()
        if (name_en !== account.name_en) body.name_en = name_en.trim()
        if (account.person) {
          if (present_address !== account.person.present_address)
            body.present_address = present_address
          if (date_of_birth && date_of_birth !== account.person.date_of_birth)
            body.date_of_birth = date_of_birth
        }
        onSave(body)
      }}
    >
      <div className="grid gap-3">
        <TextField
          label={t('citizenAccounts.edit.nameBn')}
          value={name_bn}
          onChange={(e) => setBn(e.target.value)}
        />
        <TextField
          label={t('citizenAccounts.edit.nameEn')}
          value={name_en}
          onChange={(e) => setEn(e.target.value)}
        />
        {account.person ? (
          <>
            <TextField
              label={t('citizenAccounts.edit.address')}
              value={present_address}
              onChange={(e) => setAddress(e.target.value)}
            />
            <TextField
              type="date"
              label={t('citizenAccounts.edit.dob')}
              hint={nidDob ? t('citizenAccounts.edit.dobFromNid') : undefined}
              disabled={nidDob}
              value={date_of_birth}
              onChange={(e) => setDob(e.target.value)}
            />
          </>
        ) : null}
      </div>
    </ConfirmDialog>
  )
}

/** Change the mobile, the e-mail or the username, with a reason. */
export function EditLoginDialog({
  account,
  open,
  error,
  onCancel,
  onSave,
}: {
  account: AccountDetail
  open: boolean
  error: string | null
  onCancel: () => void
  onSave: (body: EditLoginBody) => void
}) {
  const { t } = useTranslation('iam')
  const [mobile, setMobile] = useState('')
  const [email, setEmail] = useState('')
  const [username, setUsername] = useState('')
  return (
    <ConfirmDialog
      open={open}
      error={error}
      title={t('citizenAccounts.login.title')}
      description={t('citizenAccounts.login.body')}
      confirmLabel={t('citizenAccounts.login.save')}
      requireReason
      onCancel={onCancel}
      onConfirm={(reason) => {
        const body: EditLoginBody = { reason }
        if (mobile.trim()) body.mobile = mobile.trim()
        if (email.trim()) body.email = email.trim()
        if (username.trim()) body.username = username.trim()
        onSave(body)
      }}
    >
      <div className="grid gap-3">
        <TextField
          label={t('citizenAccounts.login.mobile')}
          hint={t('citizenAccounts.login.current', { value: account.mobile || '—' })}
          inputMode="tel"
          value={mobile}
          onChange={(e) => setMobile(e.target.value)}
        />
        <TextField
          label={t('citizenAccounts.login.email')}
          hint={t('citizenAccounts.login.current', { value: account.email || '—' })}
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <TextField
          label={t('citizenAccounts.login.username')}
          hint={t('citizenAccounts.login.current', { value: account.username || '—' })}
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />
        <p className="m-0 text-[12.5px] text-muted">{t('citizenAccounts.login.verifiedNote')}</p>
      </div>
    </ConfirmDialog>
  )
}

/** Choose how to send the one-time reset link: only the channels the account has. */
export function ResetLinkDialog({
  account,
  open,
  onCancel,
  onSend,
}: {
  account: AccountDetail
  open: boolean
  onCancel: () => void
  onSend: (channel: 'SMS' | 'EMAIL') => void
}) {
  const { t } = useTranslation('iam')
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onCancel()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t('citizenAccounts.reset.title')}</DialogTitle>
          <DialogDescription>{t('citizenAccounts.reset.body')}</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onCancel}>
            {t('citizenAccounts.cancel')}
          </Button>
          <Button disabled={!account.mobile} onClick={() => onSend('SMS')}>
            {t('citizenAccounts.reset.sms')}
          </Button>
          <Button disabled={!account.email} onClick={() => onSend('EMAIL')}>
            {t('citizenAccounts.reset.email')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** Pick the person record the account should belong to, then give a reason. */
export function RelinkDialog({
  open,
  error,
  onCancel,
  onRelink,
}: {
  open: boolean
  error: string | null
  onCancel: () => void
  onRelink: (personId: string, reason: string) => void
}) {
  const { t } = useTranslation('iam')
  const [q, setQ] = useState('')
  const [picked, setPicked] = useState('')
  // a NID is never put in the address: a NID-like text is not searched
  const list = usePersonList('persons', { q: looksLikeNid(q) ? '' : q, verify_status: '' }, 1)
  const rows = q.trim().length >= 3 && !looksLikeNid(q) ? (list.data?.results ?? []) : []
  return (
    <ConfirmDialog
      open={open}
      error={error}
      confirmDisabled={!picked}
      title={t('citizenAccounts.relink.title')}
      description={t('citizenAccounts.relink.body')}
      confirmLabel={t('citizenAccounts.relink.confirm')}
      requireReason
      onCancel={onCancel}
      onConfirm={(reason) => {
        if (picked) onRelink(picked, reason)
      }}
    >
      <div className="grid gap-2">
        <TextField
          label={t('citizenAccounts.relink.search')}
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <ul className="m-0 grid list-none gap-1 p-0">
          {rows.map((p) => (
            <li key={p.id}>
              <label className="flex min-h-11 items-center gap-2">
                <input
                  type="radio"
                  name="relink-person"
                  checked={picked === p.id}
                  onChange={() => setPicked(p.id)}
                />
                {p.name_bn} {p.name_en ? `· ${p.name_en}` : ''} · {p.nid || '—'}
              </label>
            </li>
          ))}
        </ul>
      </div>
    </ConfirmDialog>
  )
}
