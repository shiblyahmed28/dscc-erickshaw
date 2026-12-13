import { useTranslation } from 'react-i18next'
import type { BlockData, BlockType, HomeMedia, Options } from '../types'
import { list, str } from '../lib'
import { BiField, Check, RowsEditor, SelectField, TextField } from './fields'

interface Props {
  type: BlockType
  data: BlockData
  onChange: (data: BlockData) => void
  options: Options
  media: HomeMedia[]
}

const bi = (key: string) => ({ [`${key}_bn`]: '', [`${key}_en`]: '' })

/** The editor of one block: the fields of its type. Fees are chosen by code; an amount is never
 * typed (the server refuses it and the public page reads the fee table). */
export function BlockForm({ type, data, onChange, options, media }: Props) {
  const { t } = useTranslation('homepage')
  const set = (key: string, value: unknown) => onChange({ ...data, [key]: value })
  const title = <BiField label={t('field.title')} data={data} name="title" onChange={set} />
  const feeOptions = [
    { value: '', label: t('field.noFee') },
    ...options.fee_codes.map((f) => ({
      value: f.code,
      label: `${f.code} — ${f.name_en}${f.amount ? ` (${f.amount})` : ''}`,
    })),
  ]

  switch (type) {
    case 'TEXT':
      return (
        <div className="grid gap-3">
          {title}
          <BiField
            label={t('field.body')}
            data={data}
            name="body"
            onChange={set}
            area
            hint={t('field.bodyHint')}
          />
        </div>
      )
    case 'STEPS':
      return (
        <div className="grid gap-3">
          {title}
          <SelectField
            label={t('field.layout')}
            value={str(data, 'layout') || 'list'}
            options={[
              { value: 'list', label: t('layout.list') },
              { value: 'three', label: t('layout.three') },
            ]}
            onChange={(v) => set('layout', v)}
          />
          <RowsEditor
            title={t('field.steps')}
            rows={list(data, 'items')}
            onChange={(rows) => set('items', rows)}
            blank={() => ({
              actor: 'you',
              ...bi('title'),
              ...bi('text'),
              fee_code: '',
              fee_codes: [],
            })}
            row={(r, s) => (
              <>
                <SelectField
                  label={t('field.actor')}
                  value={str(r, 'actor') || 'you'}
                  options={options.actors.map((a) => ({ value: a, label: t(`actor.${a}`) }))}
                  onChange={(v) => s('actor', v)}
                />
                <BiField label={t('field.stepTitle')} data={r} name="title" onChange={s} />
                <BiField label={t('field.stepText')} data={r} name="text" onChange={s} />
                <SelectField
                  label={t('field.fee')}
                  value={str(r, 'fee_code')}
                  options={feeOptions}
                  onChange={(v) => s('fee_code', v)}
                />
              </>
            )}
          />
        </div>
      )
    case 'CHECKLIST':
      return (
        <div className="grid gap-3">
          {title}
          <RowsEditor
            title={t('field.items')}
            rows={list(data, 'items')}
            onChange={(rows) => set('items', rows)}
            blank={() => ({ ...bi('text'), optional: false })}
            row={(r, s) => (
              <>
                <BiField label={t('field.itemText')} data={r} name="text" onChange={s} />
                <Check
                  label={t('field.optional')}
                  checked={r.optional === true}
                  onChange={(v) => s('optional', v)}
                />
              </>
            )}
          />
        </div>
      )
    case 'FEE_TABLE':
      return (
        <div className="grid gap-3">
          {title}
          <BiField label={t('field.note')} data={data} name="note" onChange={set} />
          <p className="m-0 text-xs text-muted">{t('field.feeReadOnly')}</p>
          <RowsEditor
            title={t('field.feeRows')}
            rows={list(data, 'items')}
            onChange={(rows) => set('items', rows)}
            blank={() => ({
              fee_codes: [options.fee_codes[0]?.code ?? ''],
              ...bi('label'),
              ...bi('when'),
              ...bi('note'),
            })}
            row={(r, s) => {
              const codes = Array.isArray(r.fee_codes) ? (r.fee_codes as string[]) : []
              return (
                <>
                  {[0, 1, 2].map((slot) => (
                    <SelectField
                      key={slot}
                      label={t('field.feeN', { n: slot + 1 })}
                      value={codes[slot] ?? ''}
                      options={feeOptions}
                      onChange={(v) => {
                        const next = [...codes]
                        next[slot] = v
                        s('fee_codes', next.filter(Boolean))
                      }}
                    />
                  ))}
                  <BiField
                    label={t('field.label')}
                    data={r}
                    name="label"
                    onChange={s}
                    hint={t('field.labelHint')}
                  />
                  <BiField label={t('field.when')} data={r} name="when" onChange={s} />
                </>
              )
            }}
          />
        </div>
      )
    case 'PICTURE_GUIDE': {
      const images = media.filter((m) => m.kind === 'IMAGE')
      return (
        <div className="grid gap-3">
          {title}
          <RowsEditor
            title={t('field.guideSteps')}
            rows={list(data, 'steps')}
            onChange={(rows) => set('steps', rows)}
            blank={() => ({
              screen: 'form',
              media_id: '',
              ...bi('title'),
              points_bn: [],
              points_en: [],
              ...bi('tip'),
            })}
            row={(r, s) => (
              <>
                <SelectField
                  label={t('field.screen')}
                  value={str(r, 'media_id') ? '' : str(r, 'screen') || 'form'}
                  options={[
                    { value: '', label: t('field.useImage') },
                    ...options.screens.map((v) => ({ value: v, label: t(`screen.${v}`) })),
                  ]}
                  onChange={(v) => s('screen', v)}
                />
                <SelectField
                  label={t('field.image')}
                  value={str(r, 'media_id')}
                  options={[
                    { value: '', label: t('field.noImage') },
                    ...images.map((m) => ({ value: m.id, label: m.title || m.alt_en })),
                  ]}
                  onChange={(v) => s('media_id', v)}
                />
                <BiField label={t('field.stepTitle')} data={r} name="title" onChange={s} />
                {(['bn', 'en'] as const).map((lang) => (
                  <div key={lang} className="grid gap-1">
                    <label className="text-xs text-muted" htmlFor={`pts-${lang}`}>
                      {t('field.points')} ({lang === 'bn' ? 'বাংলা' : 'English'})
                    </label>
                    <textarea
                      id={`pts-${lang}`}
                      lang={lang}
                      className="min-h-20 rounded-md border border-input bg-transparent px-3 py-2 text-sm"
                      value={(Array.isArray(r[`points_${lang}`])
                        ? (r[`points_${lang}`] as string[])
                        : []
                      ).join('\n')}
                      onChange={(e) => s(`points_${lang}`, e.target.value.split('\n'))}
                    />
                  </div>
                ))}
                <BiField label={t('field.tip')} data={r} name="tip" onChange={s} />
              </>
            )}
          />
        </div>
      )
    }
    case 'FAQ':
      return (
        <div className="grid gap-3">
          {title}
          <RowsEditor
            title={t('field.questions')}
            rows={list(data, 'items')}
            onChange={(rows) => set('items', rows)}
            blank={() => ({ ...bi('q'), ...bi('a') })}
            row={(r, s) => (
              <>
                <BiField label={t('field.question')} data={r} name="q" onChange={s} />
                <BiField
                  label={t('field.answer')}
                  data={r}
                  name="a"
                  onChange={s}
                  area
                  hint={t('field.bodyHint')}
                />
              </>
            )}
          />
        </div>
      )
    case 'NOTICES':
      return (
        <div className="grid gap-3">
          {title}
          <TextField
            label={t('field.limit')}
            type="number"
            value={String(data.limit ?? 5)}
            onChange={(v) => set('limit', Number(v) || 1)}
          />
          <p className="m-0 text-xs text-muted">{t('field.noticesFrom')}</p>
        </div>
      )
    case 'CONTACT':
      return (
        <div className="grid gap-3">
          {title}
          <p className="m-0 text-xs text-muted">{t('field.contactFrom')}</p>
          <RowsEditor
            title={t('field.lines')}
            rows={list(data, 'lines')}
            onChange={(rows) => set('lines', rows)}
            blank={() => ({ ...bi('label'), ...bi('value') })}
            row={(r, s) => (
              <>
                <BiField label={t('field.label')} data={r} name="label" onChange={s} />
                <BiField label={t('field.value')} data={r} name="value" onChange={s} />
              </>
            )}
          />
        </div>
      )
    case 'CTA':
      return (
        <div className="grid gap-3">
          <BiField label={t('field.label')} data={data} name="label" onChange={set} />
          <TextField
            label={t('field.href')}
            value={str(data, 'href')}
            onChange={(v) => set('href', v)}
          />
          <SelectField
            label={t('field.style')}
            value={str(data, 'style') || 'primary'}
            options={['primary', 'line', 'gold'].map((v) => ({ value: v, label: t(`style.${v}`) }))}
            onChange={(v) => set('style', v)}
          />
        </div>
      )
    case 'HERO':
      return (
        <div className="grid gap-3">
          <BiField label={t('field.heading')} data={data} name="heading" onChange={set} />
          <BiField label={t('field.lead')} data={data} name="lead" onChange={set} area />
          <BiField label={t('field.caption')} data={data} name="caption" onChange={set} />
          <p className="m-0 text-xs text-muted">{t('field.heroPhoto')}</p>
          <RowsEditor
            title={t('field.quick')}
            rows={list(data, 'quick')}
            onChange={(rows) => set('quick', rows)}
            max={6}
            blank={() => ({ ...bi('label'), href: '', style: 'line' })}
            row={(r, s) => (
              <>
                <BiField label={t('field.label')} data={r} name="label" onChange={s} />
                <TextField
                  label={t('field.href')}
                  value={str(r, 'href')}
                  onChange={(v) => s('href', v)}
                />
              </>
            )}
          />
        </div>
      )
    case 'HELP_BAND':
      return (
        <div className="grid gap-3">
          {title}
          <BiField label={t('field.text')} data={data} name="text" onChange={set} />
          <p className="m-0 text-xs text-muted">{t('field.contactFrom')}</p>
        </div>
      )
    case 'SERVICE_CARDS':
    case 'STATUS_CHECK':
      return <p className="m-0 text-sm text-muted">{t(`noFields.${type}`)}</p>
  }
}
