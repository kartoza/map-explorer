import { describe, expect, it } from 'vitest'
import * as entry from './index'

describe('package entry', () => {
  it('exports what hosts build on', () => {
    for (const name of ['MapExplorer', 'DataSourceProvider', 'createMemoryDataSource', 'mapExplorerTheme', 'loadLayerOntoMap', 'isMapViewUrlParamSet']) {
      expect(entry).toHaveProperty(name)
    }
  })
})
