import { useTranslation } from 'react-i18next'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { asText, COMPANY_FIELDS, MODEL_FIELDS, QUOTA_FIELDS } from '../fields'

type Sections = Record<string, Record<string, unknown>>
type Owner = { name?: string; nid?: string; mobile?: string }

function List({ rows }: { rows: [string, string][] }) {
  return (
    <dl className="m-0 grid gap-2 sm:grid-cols-2">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs text-muted">{label}</dt>
          <dd className="m-0 break-words">{value || '—'}</dd>
        </div>
      ))}
    </dl>
  )
}

/** The submitted manufacturer, model or quota form (only the parts it has), read only: the officer's review, the committee's round and the
 * applicant after the submit. NIDs are shown in full to those who may see the application. */
export function ManufacturerSections({ sections }: { sections: Sections }) {
  const { t } = useTranslation('manufacturer')
  const lang = useLang()
  const company = asText(sections.company)
  const model = asText(sections.model)
  const quota = asText(sections.quota)
  const meter = (sections.model?.speedometer ?? {}) as Record<string, string>
  const people = ((sections.owners?.people ?? []) as Owner[]) || []
  const field = (name: string) => t(`application.field.${name}`)
  const heading = (name: string) => (
    <h3 className="m-0 text-sm font-semibold">{t(`application.section.${name}`)}</h3>
  )
  return (
    <div className="grid gap-4">
      {sections.company ? (
        <div className="grid gap-2">
          {heading('company')}
          <List
            rows={[
              ...COMPANY_FIELDS.map((f): [string, string] => [
                field(f.name),
                company[f.name] ?? '',
              ]),
              [
                t('application.factoryPoint'),
                company.factory_lat ? `${company.factory_lat}, ${company.factory_lon}` : '',
              ],
            ]}
          />
        </div>
      ) : null}
      {sections.owners ? (
        <div className="grid gap-2">
          {heading('owners')}
          {people.map((p, i) => (
            <div key={i}>
              <h4 className="m-0 text-xs text-muted">
                {t('application.owner', { n: formatNumber(i + 1, lang) })}
              </h4>
              <List
                rows={[
                  [field('person_name'), p.name ?? ''],
                  [field('nid'), p.nid ?? ''],
                  [field('mobile'), p.mobile ?? ''],
                ]}
              />
            </div>
          ))}
        </div>
      ) : null}
      {sections.model ? (
        <div className="grid gap-2">
          {heading('model')}
          <List
            rows={[
              ...MODEL_FIELDS.map((f): [string, string] => [field(f.name), model[f.name] ?? '']),
              [field('seats'), model.seats ?? ''],
              [
                field('battery_type'),
                model.battery_type
                  ? t(`application.battery.${model.battery_type}`, {
                      defaultValue: model.battery_type,
                    })
                  : '',
              ],
              [
                field('speedometer_id'),
                meter.maker ? `${meter.maker} · ${meter.model} · ${meter.buet_approval_no}` : '',
              ],
            ]}
          />
        </div>
      ) : null}
      {sections.quota ? (
        <div className="grid gap-2">
          {heading('quota')}
          <List
            rows={QUOTA_FIELDS.map((f): [string, string] => [field(f.name), quota[f.name] ?? ''])}
          />
        </div>
      ) : null}
    </div>
  )
}
