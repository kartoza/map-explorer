import type { DataSource } from '../dataSource'
import type { CatalogueConnection, LayerCollectionDetail, S3LayerCatalog } from '../types'

export interface MemoryDataSourceOptions extends Partial<DataSource> {
  catalogue?: CatalogueConnection[]
  layers?: S3LayerCatalog
  collections?: LayerCollectionDetail[]
  /** Saved styles keyed by `${connectionId}:${styleKey}`. */
  styles?: Record<string, Record<string, unknown>>
}

/**
 * An in-memory DataSource for tests. Pass data through the shorthand options
 * (`catalogue`, `layers`, `collections`, `styles`), or override any method
 * directly. Optional methods stay absent unless you pass them.
 */
export function createMemoryDataSource(options: MemoryDataSourceOptions = {}): DataSource {
  const { catalogue = [], layers, collections = [], styles = {}, ...overrides } = options
  return {
    listLayers: async () =>
      layers ?? {
        hasConnections: catalogue.length > 0,
        entries: catalogue.flatMap((connection) =>
          connection.entries.flatMap((entry) => (entry.kind === 'group' ? entry.layers : [entry])).map((layer) => ({
            connectionId: connection.connectionId,
            connectionName: connection.connectionName,
            bucketName: connection.bucket,
            key: layer.key,
            format: layer.format,
          }))
        ),
      },
    getCatalogue: async () => catalogue,
    listCollections: async () => collections,
    getCollection: async (id) => {
      const found = collections.find((collection) => collection.id === id)
      if (!found) throw new Error(`No collection ${id}`)
      return found
    },
    layerUrl: (connectionId, key, opts) => {
      const path = `/memory/${encodeURIComponent(connectionId)}/${key.split('/').map(encodeURIComponent).join('/')}`
      return opts?.worker ? `http://localhost${path}?worker=1` : path
    },
    thumbnailUrl: async (connectionId, key) => `/memory/${encodeURIComponent(connectionId)}/${key}`,
    getStyle: async (connectionId, styleKey) => styles[`${connectionId}:${styleKey}`] ?? null,
    ...overrides,
  }
}
