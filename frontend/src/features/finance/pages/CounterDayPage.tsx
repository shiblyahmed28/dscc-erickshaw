import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { TextField } from '@/features/iam/components/fields'
import { useAccess } from '@/shared/auth/useAccess'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type CounterDay, useCloseDay, useDays, useMyDay, useVerifyDay } from '../api/opsApi'

function Totals({ day }: { day: CounterDay }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const rows = Object.entries(day.totals).flatMap(([payee, byChannel]) =>
    Object.entries(byChannel).map(([channel, amount]) => ({ payee, channel, amount })),
  )
  if (rows.length === 0) return <p className="m-0 text-sm text-muted">{t('day.nothing')}</p>
  return (
    <table className="w-full text-sm" aria-label={t('day.totals')}>
      <tbody>
        {rows.map((r) => (
          <tr key={`${r.payee}-${r.channel}`}>
            <td className="py-0.5">{t(`day.payee.${r.payee}`, { defaultValue: r.payee })}</td>
            <td className="py-0.5">{t(`pay.channel.${r.channel}`, { defaultValue: r.channel })}</td>
            <td className="py-0.5 text-right">{formatMoney(r.amount, lang)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/** The counter operator's cash day (W3.2): totals by payee and channel, count the cash, close;
 * a supervisor verifies the closed days. */
export default function CounterDayPage() {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const apiError = useApiError()
  const mine = useMyDay()
  const close = useCloseDay()
  const verify = useVerifyDay()
  // the list of days waiting for a check is the supervisor's: others would only get a 404
  const waiting = useDays('CLOSED', useAccess().has('reconciliation.manage'))
  const [counted, setCounted] = useState('')
  const [note, setNote] = useState('')
  const day = mine.data
  if (mine.isLoading || !day) return <LoadingState />
  const diff = counted === '' ? null : Number(counted) - Number(day.cash_system)
  return (
    <div className="grid gap-4">
      <PageHeader title={t('day.title')} subtitle={t('day.subtitle')} />
      <section className="grid gap-3 rounded-2xl border border-line bg-surface p-4">
        <p className="m-0 font-semibold">
          {formatDate(day.day, lang)} · {t(`day.status.${day.status}`)}
        </p>
        <Totals day={day} />
        <p className="m-0 text-lg">
          {t('day.cashSystem')}: <strong>{formatMoney(day.cash_system, lang)}</strong>
        </p>
        {day.status === 'OPEN' ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField
              label={t('day.counted')}
              inputMode="decimal"
              value={counted}
              onChange={(e) => setCounted(e.target.value)}
            />
            <TextField
              label={t('day.note')}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            {diff !== null && diff !== 0 ? (
              <p role="status" className="m-0 text-sm text-warn sm:col-span-2">
                {t('day.differs', { amount: formatMoney(String(diff), lang) })}
              </p>
            ) : null}
            <Button
              className="min-h-11 justify-self-start"
              disabled={close.isPending || counted === '' || (diff !== 0 && !note.trim())}
              onClick={() =>
                void close
                  .mutateAsync({ cash_counted: counted, note })
                  .then(() => toast.success(t('day.closed')))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('day.close')}
            </Button>
          </div>
        ) : (
          <p className="m-0 text-sm">
            {t('day.counted')}: {formatMoney(day.cash_counted ?? '0', lang)} · {t('day.difference')}
            : {formatMoney(day.difference, lang)}
            {day.note ? ` · ${day.note}` : ''}
          </p>
        )}
      </section>
      <Can perm="reconciliation.manage">
        <section className="grid gap-3" aria-label={t('day.toVerify')}>
          <h3 className="m-0 text-base font-semibold">{t('day.toVerify')}</h3>
          {(waiting.data?.results ?? []).filter((d) => d.operator.id !== day.operator.id).length ===
          0 ? (
            <p className="m-0 text-sm text-muted">{t('day.noneToVerify')}</p>
          ) : (
            <ul className="m-0 grid list-none gap-2 p-0">
              {waiting.data?.results
                .filter((d) => d.operator.id !== day.operator.id)
                .map((d) => (
                  <li
                    key={d.id}
                    className="grid gap-1 rounded-xl border border-line bg-surface p-3"
                  >
                    <span>
                      {d.operator.name} · {formatDate(d.day, lang)} ·{' '}
                      {formatMoney(d.cash_system, lang)}
                    </span>
                    <span className="text-sm">
                      {t('day.difference')}: {formatMoney(d.difference, lang)}
                      {d.note ? ` · ${d.note}` : ''}
                    </span>
                    <Button
                      size="sm"
                      className="min-h-11 justify-self-start"
                      disabled={verify.isPending}
                      onClick={() =>
                        void verify
                          .mutateAsync(d.id)
                          .then(() => toast.success(t('day.verified')))
                          .catch((e: unknown) => toast.error(apiError(e)))
                      }
                    >
                      {t('day.verify')}
                    </Button>
                  </li>
                ))}
            </ul>
          )}
        </section>
      </Can>
    </div>
  )
}
