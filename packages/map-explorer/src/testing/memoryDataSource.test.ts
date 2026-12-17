import { describe, it, expect } from 'vitest'
import { createMemoryDataSource } from './memoryDataSource'
import type { CatalogueConnection } from '../types'

const catalogue: CatalogueConnection[] = [
  {
    connectionId: 'c1',
    connectionName: 'Main',
    bucket: 'b',
    fromCatalog: true,
    entries: [
      { kind: 'layer', name: 'Roads', key: 'roads.pmtiles', format: 'pmtiles', folder: '', thumbnailKey: null, size: 1, updated: null },
    ],
  },
]

describe('createMemoryDataSource', () => {
  it('derives the layer list from the catalogue', async () => {
    const source = createMemoryDataSource({ catalogue })
    await expect(source.listLayers()).resolves.toEqual({
      hasConnections: true,
      entries: [{ connectionId: 'c1', connectionName: 'Main', bucketName: 'b', key: 'roads.pmtiles', format: 'pmtiles' }],
    })
  })

  it('leaves optional methods undefined', () => {
    const source = createMemoryDataSource()
    expect(source.editStyle).toBeUndefined()
    expect(source.getExtraCatalogueSections).toBeUndefined()
  })

  it('gives worker URLs an absolute form', () => {
    const source = createMemoryDataSource()
    expect(source.layerUrl('c1', 'a b.pmtiles')).toBe('/memory/c1/a%20b.pmtiles')
    expect(source.layerUrl('c1', 'x.copc.laz', { worker: true })).toMatch(/^http:\/\//)
  })
})
