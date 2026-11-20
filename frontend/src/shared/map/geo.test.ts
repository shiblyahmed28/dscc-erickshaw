import { describe, expect, it } from 'vitest'
import { featureAt, type GeoCollection } from './geo'

const square = (x: number, y: number) => [
  [
    [x, y],
    [x + 1, y],
    [x + 1, y + 1],
    [x, y + 1],
    [x, y],
  ],
]
const data: GeoCollection = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      id: 'a',
      properties: { number: 1 },
      geometry: { type: 'MultiPolygon', coordinates: [square(0, 0)] },
    },
    {
      type: 'Feature',
      id: 'b',
      properties: { number: 2 },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [10, 10],
            [14, 10],
            [14, 14],
            [10, 14],
            [10, 10],
          ],
          [
            [11, 11],
            [13, 11],
            [13, 13],
            [11, 13],
            [11, 11],
          ],
        ],
      },
    },
  ],
}

describe('featureAt', () => {
  it('finds the polygon that contains the point', () => {
    expect(featureAt(data, 0.5, 0.5)?.properties.number).toBe(1)
    expect(featureAt(data, 10.5, 10.5)?.properties.number).toBe(2)
  })
  it('ignores holes and points outside every shape', () => {
    expect(featureAt(data, 12, 12)).toBeNull() // inside the hole of b
    expect(featureAt(data, 5, 5)).toBeNull()
    expect(featureAt(undefined, 0, 0)).toBeNull()
  })
})
