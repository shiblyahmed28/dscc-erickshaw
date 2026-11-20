import { describe, expect, it } from 'vitest'
import { parseGeometry } from './geojson'

const LINE = {
  type: 'LineString',
  coordinates: [
    [90.4, 23.7],
    [90.41, 23.71],
  ],
}
const POLY = {
  type: 'Polygon',
  coordinates: [
    [
      [90.4, 23.7],
      [90.41, 23.7],
      [90.41, 23.71],
      [90.4, 23.7],
    ],
  ],
}

describe('parseGeometry', () => {
  it('accepts a geometry, a Feature and a one-feature collection', () => {
    for (const data of [
      LINE,
      { type: 'Feature', geometry: LINE, properties: {} },
      { type: 'FeatureCollection', features: [{ type: 'Feature', geometry: LINE }] },
    ]) {
      const r = parseGeometry(JSON.stringify(data), 'lines')
      expect(r).toEqual({ ok: true, geometry: LINE })
    }
  })

  it('accepts the Multi variants of the right kind', () => {
    expect(
      parseGeometry(
        JSON.stringify({ type: 'MultiLineString', coordinates: [LINE.coordinates] }),
        'lines',
      ).ok,
    ).toBe(true)
    expect(
      parseGeometry(
        JSON.stringify({ type: 'MultiPolygon', coordinates: [POLY.coordinates] }),
        'polygons',
      ).ok,
    ).toBe(true)
  })

  it('reports empty input, bad JSON, wrong types and malformed coordinates', () => {
    expect(parseGeometry('  ', 'lines')).toEqual({ ok: false, error: 'empty' })
    expect(parseGeometry('{nope', 'lines')).toEqual({ ok: false, error: 'json' })
    expect(parseGeometry(JSON.stringify(POLY), 'lines')).toEqual({ ok: false, error: 'type' })
    expect(parseGeometry(JSON.stringify(LINE), 'polygons')).toEqual({ ok: false, error: 'type' })
    expect(
      parseGeometry(JSON.stringify({ type: 'Point', coordinates: [90, 23] }), 'lines'),
    ).toEqual({ ok: false, error: 'type' })
    expect(parseGeometry('null', 'lines')).toEqual({ ok: false, error: 'type' })
    expect(
      parseGeometry(JSON.stringify({ type: 'FeatureCollection', features: [] }), 'lines'),
    ).toEqual({ ok: false, error: 'type' })
    expect(parseGeometry(JSON.stringify({ type: 'LineString', coordinates: [] }), 'lines')).toEqual(
      { ok: false, error: 'coordinates' },
    )
    expect(
      parseGeometry(
        JSON.stringify({
          type: 'LineString',
          coordinates: [
            ['a', 'b'],
            ['c', 'd'],
          ],
        }),
        'lines',
      ),
    ).toEqual({ ok: false, error: 'coordinates' })
  })
})
