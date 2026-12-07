import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { apiFetch } from '@/shared/api/client'
import { useApiError } from '@/shared/api/useApiError'
import { useMe } from '@/shared/auth/useMe'
import { useAccess } from '@/shared/auth/useAccess'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  useCreateRole,
  useDeleteRole,
  usePermissions,
  useRolePermissions,
  useRoles,
  useOffices,
  useSaveRole,
  useSetRoleActive,
  type RoleFields,
} from '@/features/iam/api/iamApi'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { PermissionMatrix } from '@/features/iam/components/PermissionMatrix'
import { ScopePicker } from '@/features/iam/components/ScopePicker'
import { permissionDiff, type ScopeType } from '@/features/iam/types'

const BLANK: RoleFields = {
  name_bn: '',
  name_en: '',
  description_bn: '',
  description_en: '',
  rank: 0,
  default_scope_type: 'ALL',
  default_scope_ids: [],
}
/** The organisation kinds a super administrator may make a role for (W1.1). */
const ROLE_KINDS = ['DSCC', 'POLICE', 'MANUFACTURER', 'COMMITTEE'] as const
const CODE_RE = /^[a-z][a-z0-9_]{2,49}$/

/** Create (``/roles/new``) or edit (``/roles/:id``) a role and its permission matrix. */
export default function RoleEditorPage() {
  const { id } = useParams<{ id: string }>()
  const isNew = id === undefined
  const { t } = useTranslation('iam')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const access = useAccess()
  const roles = useRoles()
  const catalogue = usePermissions()
  const current = useRolePermissions(id)
  const create = useCreateRole()
  const save = useSaveRole(id ?? '')
  const remove = useDeleteRole(id ?? '')
  const setActive = useSetRoleActive(id ?? '')
  const offices = useOffices()

  const me = useMe()
  const role = roles.data?.find((r) => r.id === id)
  const [code, setCode] = useState('')
  const [copyFrom, setCopyFrom] = useState('')
  const [fields, setFields] = useState<RoleFields | null>(null)
  const [selected, setSelected] = useState<Set<string> | null>(null)
  const [diffOpen, setDiffOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [codeError, setCodeError] = useState(false)
  const [kind, setKind] = useState('')
  const [query, setQuery] = useState('')

  if (roles.isLoading || catalogue.isLoading || (!isNew && current.isLoading))
    return <LoadingState />
  if (roles.isError || catalogue.isError) {
    return <ErrorState message={apiError(roles.error ?? catalogue.error)} />
  }
  if (!isNew && !role) return <ErrorState message={t('roleEditor.notFound')} />

  const serverCodes = new Set(current.data?.codes ?? [])
  const form: RoleFields =
    fields ??
    (role
      ? {
          name_bn: role.name_bn,
          name_en: role.name_en,
          description_bn: role.description_bn,
          description_en: role.description_en,
          rank: role.rank,
          default_scope_type: (role.default_scope_type ?? 'ALL') as ScopeType,
          default_scope_ids: [...(role.default_scope_ids ?? [])],
        }
      : BLANK)
  const codes = selected ?? serverCodes
  const diff = permissionDiff(serverCodes, codes)
  const fieldsDirty = fields !== null
  const codesDirty = !isNew && (diff.added.length > 0 || diff.removed.length > 0)
  const dirty = fieldsDirty || codesDirty || (isNew && (code !== '' || selected !== null))
  // a DSCC administrator sees the committee roles (to grant them) but does not edit them
  const foreign = Boolean(
    role &&
    me.data?.organisation &&
    !me.data.is_super_admin &&
    role.organisation_kind !== me.data.organisation.kind,
  )
  // X10.1: only the super administrator edits the super admin and DSCC admin roles
  const adminRole = role?.code === 'super_admin' || role?.code === 'dscc_admin'
  const canManage =
    access.has('role.manage') && !foreign && (!adminRole || me.data?.is_super_admin === true)
  const locked = !canManage || role?.code === 'super_admin'
  const setField = <K extends keyof RoleFields>(key: K, value: RoleFields[K]) =>
    setFields({ ...form, [key]: value })
  const nameOf = (c: string) => {
    const p = catalogue.data?.find((x) => x.code === c)
    return p ? pickLang(p as unknown as Record<string, unknown>, 'name', lang) : c
  }
  const fail = (e: unknown) => setMessage(apiError(e))

  const startSave = () => {
    setMessage(null)
    if (form.default_scope_type !== 'ALL' && form.default_scope_ids.length === 0) {
      setMessage(t('roleEditor.defaultZonesNeeded')) // the server refuses it (SCOPE_INVALID)
      return
    }
    if (isNew) {
      if (!CODE_RE.test(code)) {
        setCodeError(true)
        return
      }
      create.mutate(
        {
          ...form,
          code,
          copy_from: copyFrom || null,
          permissions: [...codes].sort(),
          ...(kind ? { organisation_kind: kind } : {}),
        },
        {
          onSuccess: (r) => {
            toast.success(t('roleEditor.created'))
            // show what the server saved, not the ticks of the form (X10.1)
            setFields(null)
            setSelected(null)
            void navigate(`/roles/${r.id}`)
          },
          onError: fail,
        },
      )
    } else if (codesDirty) setDiffOpen(true)
    else runSave()
  }
  const runSave = () => {
    setDiffOpen(false)
    save.mutate(
      { fields: fieldsDirty ? form : null, codes: codesDirty ? [...codes].sort() : null },
      {
        onSuccess: () => {
          setFields(null)
          setSelected(null)
          toast.success(t('roleEditor.saved'))
        },
        onError: fail,
      },
    )
  }
  const pickCopy = async (value: string) => {
    setCopyFrom(value)
    if (!value) return setSelected(null)
    try {
      const res = await apiFetch<{ codes: string[] }>(`/iam/roles/${value}/permissions/`)
      setSelected(new Set(res.codes))
    } catch (e) {
      fail(e)
    }
  }

  const title = isNew
    ? t('roleEditor.newTitle')
    : pickLang(role as unknown as Record<string, unknown>, 'name', lang)

  return (
    <div className="grid gap-4">
      <PageHeader
        title={title}
        subtitle={role?.code}
        actions={
          !isNew && canManage && !role?.is_system ? (
            <div className="flex flex-wrap gap-2">
              <Button
                variant="ghost"
                disabled={setActive.isPending}
                onClick={() =>
                  setActive.mutate(!role?.is_active, {
                    onSuccess: () =>
                      toast.success(
                        t(role?.is_active ? 'roleEditor.deactivated' : 'roleEditor.activated'),
                      ),
                    onError: fail,
                  })
                }
              >
                {t(role?.is_active ? 'roleEditor.deactivate' : 'roleEditor.activate')}
              </Button>
              <Button variant="destructive" onClick={() => setDeleting(true)}>
                {t('roleEditor.delete')}
              </Button>
            </div>
          ) : null
        }
      />
      {role && !role.is_active ? (
        <p role="status" className="m-0 rounded-md border border-line p-3 text-sm">
          {t('roleEditor.inactiveNote')}
        </p>
      ) : null}
      {role?.is_system ? (
        <p className="m-0 text-sm text-muted">{t('roleEditor.systemNote')}</p>
      ) : null}
      {role?.code === 'super_admin' ? (
        <p className="m-0 text-sm text-muted">{t('roleEditor.superAdminNote')}</p>
      ) : null}
      {message ? (
        <p role="alert" className="m-0 rounded-md border border-bad p-3 text-bad">
          {message}
        </p>
      ) : null}

      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <h3 className="m-0 text-base font-semibold">{t('roleEditor.basics')}</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          {isNew ? (
            <TextField
              label={t('roleEditor.code')}
              value={code}
              error={codeError ? t('roleEditor.code') : undefined}
              onChange={(e) => {
                setCode(e.target.value)
                setCodeError(false)
              }}
            />
          ) : null}
          {isNew ? (
            <Field label={t('roleEditor.copyFrom')}>
              {(fid) => (
                <select
                  id={fid}
                  className={selectClass}
                  value={copyFrom}
                  onChange={(e) => void pickCopy(e.target.value)}
                >
                  <option value="">{t('roleEditor.noCopy')}</option>
                  {roles.data?.map((r) => (
                    <option key={r.id} value={r.id}>
                      {pickLang(r as unknown as Record<string, unknown>, 'name', lang)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          ) : null}
          {isNew && me.data?.is_super_admin ? (
            <Field label={t('roleEditor.kind')}>
              {(fid) => (
                <select
                  id={fid}
                  className={selectClass}
                  value={kind}
                  onChange={(e) => setKind(e.target.value)}
                >
                  <option value="">{t('roleKind.DSCC')}</option>
                  {ROLE_KINDS.filter((k) => k !== 'DSCC').map((k) => (
                    <option key={k} value={k}>
                      {t(`roleKind.${k}`)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          ) : null}
          <TextField
            label={t('roleEditor.nameBn')}
            value={form.name_bn}
            disabled={!canManage}
            onChange={(e) => setField('name_bn', e.target.value)}
          />
          <TextField
            label={t('roleEditor.nameEn')}
            value={form.name_en}
            disabled={!canManage}
            onChange={(e) => setField('name_en', e.target.value)}
          />
          <TextField
            label={t('roleEditor.descBn')}
            value={form.description_bn}
            disabled={!canManage}
            onChange={(e) => setField('description_bn', e.target.value)}
          />
          <TextField
            label={t('roleEditor.descEn')}
            value={form.description_en}
            disabled={!canManage}
            onChange={(e) => setField('description_en', e.target.value)}
          />
          <TextField
            label={t('roleEditor.rank')}
            type="number"
            min={0}
            max={100}
            value={form.rank}
            disabled={!canManage}
            onChange={(e) => setField('rank', Number(e.target.value))}
          />
        </div>
      </section>

      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <h3 className="m-0 text-base font-semibold">{t('roleEditor.defaultZones')}</h3>
        <p className="m-0 text-sm text-muted">{t('roleEditor.defaultZonesNote')}</p>
        <div className="max-w-md">
          <ScopePicker
            label={t('roleEditor.defaultZones')}
            scopeType={form.default_scope_type}
            scopeIds={form.default_scope_ids}
            offices={offices.data}
            disabled={!canManage}
            onChange={(next) =>
              setFields({
                ...form,
                default_scope_type: next.scope_type,
                default_scope_ids: next.scope_ids,
              })
            }
          />
        </div>
      </section>

      <section className="grid gap-2">
        <h3 className="m-0 text-base font-semibold">{t('roleEditor.matrix')}</h3>
        <div className="max-w-md">
          <TextField
            label={t('roleEditor.search')}
            type="search"
            placeholder={t('roleEditor.searchPlaceholder')}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <PermissionMatrix
          permissions={(catalogue.data ?? []).filter((p) => matches(p, query))}
          value={role?.code === 'super_admin' ? new Set(catalogue.data?.map((p) => p.code)) : codes}
          onChange={setSelected}
          readOnly={locked}
        />
      </section>

      {!locked ? (
        <div className="flex flex-wrap items-center gap-3">
          <Button disabled={!dirty || create.isPending || save.isPending} onClick={startSave}>
            {isNew ? t('roleEditor.create') : t('roleEditor.save')}
          </Button>
          {dirty ? <span className="text-sm text-muted">{t('roleEditor.unsaved')}</span> : null}
        </div>
      ) : null}

      <Dialog open={diffOpen} onOpenChange={(o) => !o && setDiffOpen(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('roleEditor.diffTitle')}</DialogTitle>
            <DialogDescription>
              {t('roleEditor.diffSummary', {
                added: formatNumber(diff.added.length, lang),
                removed: formatNumber(diff.removed.length, lang),
              })}
            </DialogDescription>
          </DialogHeader>
          {diff.added.length ? (
            <div>
              <strong>
                {t('roleEditor.diffAdded', { count: formatNumber(diff.added.length, lang) })}
              </strong>
              <ul className="m-0 mt-1 pl-5">
                {diff.added.map((c) => (
                  <li key={c}>{nameOf(c)}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {diff.removed.length ? (
            <div>
              <strong>
                {t('roleEditor.diffRemoved', { count: formatNumber(diff.removed.length, lang) })}
              </strong>
              <ul className="m-0 mt-1 pl-5">
                {diff.removed.map((c) => (
                  <li key={c}>{nameOf(c)}</li>
                ))}
              </ul>
            </div>
          ) : null}
          <DialogFooter>
            <Button variant="ghost" onClick={() => setDiffOpen(false)}>
              <CancelLabel />
            </Button>
            <Button onClick={runSave}>{t('roleEditor.save')}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={deleting}
        title={t('roleEditor.deleteTitle')}
        description={t('roleEditor.deleteBody')}
        destructive
        confirmLabel={t('roleEditor.delete')}
        onCancel={() => setDeleting(false)}
        onConfirm={() => {
          setDeleting(false)
          remove.mutate(undefined, {
            onSuccess: () => {
              toast.success(t('roleEditor.deleted'))
              void navigate('/roles')
            },
            onError: fail,
          })
        }}
      />
    </div>
  )
}

/** Does a permission match the search (its code or its name in either language)? */
function matches(p: { code: string; name_bn: string; name_en: string }, query: string) {
  const q = query.trim().toLowerCase()
  if (!q) return true
  return [p.code, p.name_bn, p.name_en].some((v) => v.toLowerCase().includes(q))
}

function CancelLabel() {
  const { t } = useTranslation('common')
  return <>{t('action.cancel')}</>
}
