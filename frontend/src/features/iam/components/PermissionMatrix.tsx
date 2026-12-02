import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { MODULES, SETTINGS_ANY } from '@/apps/officer/menu'
import { Button } from '@/shared/components/ui/button'
import { pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { PERMISSION_KINDS, type Permission, type PermissionKind } from '../types'

interface Props {
  permissions: Permission[]
  value: ReadonlySet<string>
  onChange: (next: Set<string>) => void
  readOnly?: boolean
}

/** Rows = modules, columns = PAGE · ACTION · FIELD · REPORT; each cell lists that module's codes. */
export function PermissionMatrix({ permissions, value, onChange, readOnly }: Props) {
  const { t } = useTranslation('iam')
  const lang = useLang()

  const modules = useMemo(() => {
    const order: string[] = []
    const grid = new Map<string, Map<PermissionKind, Permission[]>>()
    for (const p of permissions) {
      if (!grid.has(p.module)) {
        grid.set(p.module, new Map())
        order.push(p.module)
      }
      const row = grid.get(p.module)!
      row.set(p.kind, [...(row.get(p.kind) ?? []), p])
    }
    // the order of the menu (REVISION_X §4); anything unknown goes last
    const rank = (m: string) => {
      const i = (MODULES as readonly string[]).indexOf(m)
      return i < 0 ? MODULES.length : i
    }
    return order.sort((a, b) => rank(a) - rank(b)).map((m) => ({ module: m, cells: grid.get(m)! }))
  }, [permissions])

  // "select all" never touches the rights that change master settings (only administrators hold
  // them, REVISION_X §3): those are ticked one by one
  const bulk = (codes: string[]) => codes.filter((c) => !SETTINGS_ANY.includes(c))
  const toggleMany = (codes: string[]) => {
    const next = new Set(value)
    const allOn = codes.every((c) => next.has(c))
    for (const c of codes) {
      if (allOn) next.delete(c)
      else next.add(c)
    }
    onChange(next)
  }
  const toggle = (code: string) => toggleMany([code])
  const moduleLabel = (m: string) => t(`matrix.modules.${m}`, { defaultValue: m })

  return (
    <div className="overflow-x-auto rounded-xl border border-line bg-surface">
      {readOnly ? null : <p className="m-0 p-2 text-xs text-muted">{t('matrix.selectNote')}</p>}
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">{t('roleEditor.matrix')}</caption>
        <thead>
          <tr className="border-b border-line text-left">
            <th scope="col" className="p-2">
              {t('matrix.module')}
            </th>
            {PERMISSION_KINDS.map((kind) => {
              const codes = permissions.filter((p) => p.kind === kind).map((p) => p.code)
              return (
                <th key={kind} scope="col" className="p-2">
                  <div className="flex items-center gap-2">
                    <span>{t(`matrix.kind.${kind}`)}</span>
                    {readOnly ? null : (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        aria-label={t('matrix.selectColumn', { kind: t(`matrix.kind.${kind}`) })}
                        onClick={() => toggleMany(bulk(codes))}
                      >
                        ⇅
                      </Button>
                    )}
                  </div>
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {modules.map(({ module, cells }) => {
            const rowCodes = [...cells.values()].flat().map((p) => p.code)
            return (
              <tr key={module} className="border-b border-line align-top last:border-b-0">
                <th scope="row" className="p-2 text-left font-semibold">
                  <div className="flex items-center gap-2">
                    <span>{moduleLabel(module)}</span>
                    {readOnly ? null : (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        aria-label={t('matrix.selectRow', { module: moduleLabel(module) })}
                        onClick={() => toggleMany(bulk(rowCodes))}
                      >
                        ⇅
                      </Button>
                    )}
                  </div>
                </th>
                {PERMISSION_KINDS.map((kind) => (
                  <td key={kind} className="p-2">
                    {(cells.get(kind) ?? []).map((p) => (
                      <label
                        key={p.code}
                        title={pickLang(
                          p as unknown as Record<string, unknown>,
                          'description',
                          lang,
                        )}
                        className="flex min-h-9 items-center gap-2"
                      >
                        <input
                          type="checkbox"
                          checked={value.has(p.code)}
                          disabled={readOnly}
                          onChange={() => toggle(p.code)}
                          data-code={p.code}
                        />
                        <span>
                          {pickLang(p as unknown as Record<string, unknown>, 'name', lang)}
                        </span>
                      </label>
                    ))}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
