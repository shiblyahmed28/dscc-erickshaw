import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type Reader, useReaderActions, useReaders } from '../api/tagsApi'

const col = createColumns<Reader>()

/** The credential of a reader is shown here once, when it is made or rotated, and never again
 * (ADR-X114). Closing the box forgets it. */
function CredentialBox({
  code,
  credential,
  onClose,
}: {
  code: string
  credential: string
  onClose: () => void
}) {
  const { t } = useTranslation('tags')
  return (
    <div
      role="alert"
      data-testid="reader-credential"
      className="grid gap-2 rounded-xl border border-warn bg-surface p-4"
    >
      <h3 className="m-0 text-base font-semibold">{t('readers.credentialTitle', { code })}</h3>
      <p className="m-0 text-sm text-muted">{t('readers.credentialHelp')}</p>
      <code className="break-all rounded bg-soft p-2 font-mono text-sm">{credential}</code>
      <div>
        <Button className="min-h-11" onClick={onClose}>
          {t('readers.credentialDone')}
        </Button>
      </div>
    </div>
  )
}

function NewReader({ onMade }: { onMade: (code: string, credential: string) => void }) {
  const { t } = useTranslation('tags')
  const apiError = useApiError()
  const { create } = useReaderActions()
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const [kind, setKind] = useState('HANDHELD')
  const [lat, setLat] = useState('')
  const [lon, setLon] = useState('')
  const ready = code.trim() !== '' && name.trim() !== '' && (kind === 'HANDHELD' || (lat && lon))
  return (
    <form
      aria-label={t('readers.add')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        create.mutate(
          {
            code: code.trim(),
            name: name.trim(),
            kind: kind as 'HANDHELD' | 'FIXED',
            latitude: lat ? lat : null,
            longitude: lon ? lon : null,
            note: '',
          },
          {
            onSuccess: (made) => {
              onMade(made.reader.code, made.credential)
              setCode('')
              setName('')
              setLat('')
              setLon('')
            },
            onError: (error: unknown) => toast.error(apiError(error)),
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">{t('readers.add')}</h2>
      <p className="m-0 text-sm text-muted">{t('readers.addHelp')}</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label={t('readers.code')}
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
        <TextField
          label={t('readers.name')}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <Field label={t('readers.kind')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={kind}
              onChange={(e) => setKind(e.target.value)}
            >
              <option value="HANDHELD">{t('readers.kinds.HANDHELD')}</option>
              <option value="FIXED">{t('readers.kinds.FIXED')}</option>
            </select>
          )}
        </Field>
        <TextField label={t('readers.lat')} value={lat} onChange={(e) => setLat(e.target.value)} />
        <TextField label={t('readers.lon')} value={lon} onChange={(e) => setLon(e.target.value)} />
      </div>
      <div>
        <Button type="submit" className="min-h-11" disabled={!ready || create.isPending}>
          {t('readers.create')}
        </Button>
      </div>
    </form>
  )
}

/** The UHF readers (X13.4): register a handheld or fixed reader, rotate its credential, disable. */
export function ReadersTab() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const q = useReaders()
  const { rotate, setStatus } = useReaderActions()
  const [shown, setShown] = useState<{ code: string; credential: string } | null>(null)
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const columns = col.columns([
    col.display({
      id: 'code',
      header: t('readers.code'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.code}</span>,
    }),
    col.display({ id: 'name', header: t('readers.name'), cell: ({ row }) => row.original.name }),
    col.display({
      id: 'kind',
      header: t('readers.kind'),
      cell: ({ row }) => t(`readers.kinds.${row.original.kind}`),
    }),
    col.display({
      id: 'status',
      header: t('readers.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.status === 'ACTIVE' ? 'good' : 'neutral'}>
          {t(`readers.statuses.${row.original.status}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'seen',
      header: t('readers.lastSeen'),
      cell: ({ row }) =>
        row.original.last_seen_at ? formatDateTime(row.original.last_seen_at, lang) : '—',
    }),
    col.display({
      id: 'actions',
      header: '',
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={() =>
              rotate.mutate(row.original.id, {
                onSuccess: (done) =>
                  setShown({ code: done.reader.code, credential: done.credential }),
                onError: (error: unknown) => toast.error(apiError(error)),
              })
            }
          >
            {t('readers.rotate')}
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() =>
              setStatus.mutate(
                { id: row.original.id, enable: row.original.status !== 'ACTIVE' },
                { onError: (error: unknown) => toast.error(apiError(error)) },
              )
            }
          >
            {row.original.status === 'ACTIVE' ? t('readers.disable') : t('readers.enable')}
          </Button>
        </div>
      ),
    }),
  ])
  return (
    <div className="grid gap-4">
      {shown ? (
        <CredentialBox
          code={shown.code}
          credential={shown.credential}
          onClose={() => setShown(null)}
        />
      ) : null}
      <NewReader onMade={(code, credential) => setShown({ code, credential })} />
      <DataTable
        columns={columns}
        data={q.data?.results ?? []}
        getRowId={(r) => r.id}
        caption={t('tabs.readers')}
        isLoading={q.isPending}
        emptyTitle={t('readers.none')}
      />
    </div>
  )
}
