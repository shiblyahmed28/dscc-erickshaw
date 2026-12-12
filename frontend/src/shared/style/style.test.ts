import { describe, expect, it } from 'vitest'
import {
  FALLBACK_APPEARANCE,
  parseAppearance,
  resolveStyle,
  UI_STYLES,
  type Appearance,
  type UiStyle,
} from './styles'

const offered = (over: Partial<Appearance> = {}): Appearance => ({
  ...FALLBACK_APPEARANCE,
  ...over,
})

describe('which style is shown (X12.1)', () => {
  it.each<[string, UiStyle | null, UiStyle | null, Partial<Appearance>, UiStyle]>([
    ['nothing chosen: the default', null, null, { default: 'nothi' }, 'nothi'],
    ['the choice beats the default', null, 'poth', { default: 'nothi' }, 'poth'],
    ['?ui= beats the choice', 'classic', 'poth', { default: 'nothi' }, 'classic'],
    ['?ui= shows a style that is not offered', 'poth', null, { enabled: ['classic'] }, 'poth'],
    ['no switching: the default', null, 'poth', { user_switch: false }, 'classic'],
    [
      'a style no longer offered: the default',
      null,
      'poth',
      { default: 'nothi', enabled: ['classic', 'nothi'] },
      'nothi',
    ],
  ])('%s', (_name, url, choice, over, expected) => {
    expect(resolveStyle({ url, choice, appearance: offered(over) })).toBe(expected)
  })

  it('takes only an answer it understands', () => {
    expect(parseAppearance(undefined)).toBeNull()
    expect(parseAppearance({})).toBeNull()
    expect(parseAppearance({ default: 'neon', enabled: [] })).toBeNull()
    expect(
      parseAppearance({ default: 'poth', enabled: ['poth', 'neon'], user_switch: false }),
    ).toEqual({ default: 'poth', enabled: ['poth'], user_switch: false, fonts: {} })
  })
})

describe('colours stay in the style sheets', () => {
  // Map drawing, chart and print previews: there a colour is a value, not a theme. All of these
  // were so before X12; a new file does not join the list.
  const ALLOWED = [
    '../charts/tokens.ts',
    '../map/LocationPicker.tsx',
    '../map/layerStyle.ts',
    '../utils/colour.ts',
    '../../features/citizen/pages/VehiclesPage.tsx',
    '../../features/geo/components/ColourField.tsx',
    '../../features/police/pages/FleetMapPage.tsx',
    '../../features/profiles/pages/VehicleProfilePage.tsx',
    '../../features/garages/components/PlacesLayer.tsx',
    '../../features/map/components/GarageClusterLayer.tsx',
    '../../features/map/components/PointsLayer.tsx',
    '../../features/map/components/ScansLayer.tsx',
    '../../features/map/components/WardChoroplethLayer.tsx',
    '../../features/settings/pages/CardSettingsPage.tsx',
    '../../features/settings/pages/PlateSettingsPage.tsx',
  ]
  const sources = import.meta.glob(['../../**/*.{ts,tsx}', '!../../**/*.test.{ts,tsx}'], {
    eager: true,
    query: '?raw',
    import: 'default',
  }) as Record<string, string>

  it('no component hard-codes one', () => {
    expect(Object.keys(sources).length).toBeGreaterThan(200)
    const found = Object.entries(sources)
      .filter(([file]) => !ALLOWED.includes(file) && !file.endsWith('schema.d.ts'))
      .filter(([, text]) => /['"`]#[0-9a-fA-F]{3,8}\b|\brgba?\(|-\[#[0-9a-fA-F]{3,8}\]/.test(text))
      .map(([file]) => file)
    expect(found).toEqual([])
  })

  it('has one name and one picture for every style', () => {
    const css = import.meta.glob('./ui-styles.css', { eager: true, query: '?raw' })
    expect(Object.keys(css)).toHaveLength(1)
    const common = import.meta.glob('../../locales/*/common.json', {
      eager: true,
      import: 'default',
    }) as Record<string, { style: Record<string, string> }>
    for (const json of Object.values(common))
      for (const id of UI_STYLES) expect(json.style[id]).toBeTruthy()
  })

  it('the print rules do not hide what should print (the Path stat tiles are the headline numbers)', () => {
    const css = Object.values(
      import.meta.glob('./ui-styles.css', { eager: true, query: '?raw', import: 'default' }),
    )[0] as string
    const print = css.slice(css.indexOf('@media print'))
    expect(print).not.toMatch(/stat-row'\]\s*button/)
  })
})
