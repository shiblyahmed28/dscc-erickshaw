import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { useLang } from '@/shared/i18n/useLang'
import { getChassisRegistrations, getManufacturerProductionReport } from '../api/reportsApi'

/** X5.5: production against quota, and the chassis ↔ registration list. */
export default function ManufacturerProductionPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const production = useQuery({
    queryKey: ['reports', 'fixed', 'manufacturer-production'],
    queryFn: getManufacturerProductionReport,
  })
  const registrations = useQuery({
    queryKey: ['reports', 'fixed', 'chassis-registrations'],
    queryFn: getChassisRegistrations,
  })

  if (production.isLoading || registrations.isLoading) return <LoadingState />
  if (production.isError || registrations.isError || !production.data || !registrations.data) {
    const error = production.error ?? registrations.error
    return (
      <ErrorState
        message={error ? apiError(error) : t('reports.loadFailed')}
        onRetry={() => {
          void production.refetch()
          void registrations.refetch()
        }}
      />
    )
  }

  const totals = production.data.totals

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader title={t('reports.manufacturerProduction')} />
        <Button variant="outline" className="min-h-11" onClick={() => navigate('/reports')}>
          {t('reports.back')}
        </Button>
      </div>

      <section className="grid gap-3">
        <h2 className="text-sm font-medium">{t('reports.productionAgainstQuota')}</h2>
        <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {(
            [
              'quota_total',
              'quota_used',
              'quota_remaining',
              'chassis_created',
              'chassis_registered',
              'chassis_frozen',
            ] as const
          ).map((key) => (
            <div key={key} className="rounded-xl border border-line bg-surface p-3">
              <div className="text-xs text-muted">{t(`reports.production.${key}`)}</div>
              <strong>{totals[key]}</strong>
            </div>
          ))}
        </div>
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="bg-surface text-start">
                <th scope="col" className="p-2 text-start">
                  {t('reports.manufacturer')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.model')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.modelStatus')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.licenceNo')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.status')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.validUntil')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.quota_total')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.quota_used')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.quota_remaining')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.chassis_created')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.chassis_approved')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.chassis_sold')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.chassis_registered')}
                </th>
                <th scope="col" className="p-2 text-end">
                  {t('reports.production.chassis_frozen')}
                </th>
              </tr>
            </thead>
            <tbody>
              {production.data.rows.map((row) => (
                <tr key={`${row.manufacturer_id}-${row.model_id}`} className="border-t border-line">
                  <td className="p-2">
                    {lang === 'en' ? row.manufacturer_name_en : row.manufacturer_name_bn}
                  </td>
                  <td className="p-2">{row.model_name}</td>
                  <td className="p-2">
                    {row.model_status
                      ? t(`reports.modelStatusValues.${row.model_status}`, {
                          defaultValue: row.model_status,
                        })
                      : '—'}
                  </td>
                  <td className="p-2">{row.licence_no || '—'}</td>
                  <td className="p-2">
                    {row.licence_status
                      ? t(`licences:statuses.${row.licence_status}`, {
                          defaultValue: row.licence_status,
                        })
                      : '—'}
                  </td>
                  <td className="p-2">{row.valid_until ?? '—'}</td>
                  <td className="p-2 text-end">{row.quota_total ?? '—'}</td>
                  <td className="p-2 text-end">{row.quota_used ?? '—'}</td>
                  <td className="p-2 text-end">{row.quota_remaining ?? '—'}</td>
                  <td className="p-2 text-end">{row.chassis_created}</td>
                  <td className="p-2 text-end">{row.chassis_approved}</td>
                  <td className="p-2 text-end">{row.chassis_sold}</td>
                  <td className="p-2 text-end">{row.chassis_registered}</td>
                  <td className="p-2 text-end">{row.chassis_frozen}</td>
                </tr>
              ))}
              {production.data.rows.length === 0 ? (
                <tr>
                  <td className="p-3 text-muted" colSpan={14}>
                    {t('reports.noRows')}
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section>

      <section className="grid gap-3">
        <h2 className="text-sm font-medium">{t('reports.chassisRegistrations')}</h2>
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="bg-surface text-start">
                <th scope="col" className="p-2 text-start">
                  {t('reports.chassisNo')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.manufacturer')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.model')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.status')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.saleDate')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.buyerNid')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.registrationNo')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.ownerName')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.ownerNid')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.zone')}
                </th>
                <th scope="col" className="p-2 text-start">
                  {t('reports.ward')}
                </th>
              </tr>
            </thead>
            <tbody>
              {registrations.data.rows.map((row) => (
                <tr key={row.chassis_no} className="border-t border-line">
                  <td className="p-2">{row.chassis_no}</td>
                  <td className="p-2">{row.manufacturer}</td>
                  <td className="p-2">{row.model_name || '—'}</td>
                  <td className="p-2">{t(`reports.statusOptions.${row.status}`, row.status)}</td>
                  <td className="p-2">{row.sale_date ?? '—'}</td>
                  <td className="p-2">{row.buyer_nid || '—'}</td>
                  <td className="p-2">{row.registration_no || '—'}</td>
                  <td className="p-2">
                    {(lang === 'bn' && row.owner_name_bn) || row.owner_name || '—'}
                  </td>
                  <td className="p-2">{row.owner_nid || '—'}</td>
                  <td className="p-2">{row.zone || '—'}</td>
                  <td className="p-2">{row.ward || '—'}</td>
                </tr>
              ))}
              {registrations.data.rows.length === 0 ? (
                <tr>
                  <td className="p-3 text-muted" colSpan={11}>
                    {t('reports.noRows')}
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
