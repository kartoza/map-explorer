import { createContext, createElement, useContext, type ReactNode } from 'react'
import type {
  CatalogueConnection,
  CatalogueSection,
  LayerCollectionDetail,
  LayerCollectionSummary,
  S3LayerCatalog,
} from './types'

/**
 * Everything Map Explorer reads from its host. The library never calls a
 * backend itself: the host (CloudBench, the standalone app, a test) supplies
 * one of these.
 */
export interface DataSource {
  /** Every map-ready file the search box offers (CloudBench walks each S3 connection). */
  listLayers(): Promise<S3LayerCatalog>
  getCatalogue(): Promise<CatalogueConnection[]>
  listCollections(): Promise<LayerCollectionSummary[]>
  getCollection(id: string): Promise<LayerCollectionDetail>
  /**
   * URL that MapLibre, pmtiles and geotiff read with range requests.
   * `worker: true` means the URL is fetched from a Web Worker (COPC): it must
   * be absolute and carry any auth itself, since a Worker cannot send headers.
   */
  layerUrl(connectionId: string, key: string, options?: { worker?: boolean }): string
  /** URL of an image shown in an <img> tag, so it cannot depend on a request header. */
  thumbnailUrl(connectionId: string, key: string): Promise<string>
  /** A saved MapLibre style file by its own key, or null when there is none. */
  getStyle(connectionId: string, styleKey: string): Promise<Record<string, unknown> | null>
  /** Opens the host's style editor. When absent, the "Edit style" control is hidden. */
  editStyle?(connectionId: string, pmtilesKey: string, layerName: string): Promise<void>
  /** A URL the browser can open to download the file. When absent, no Download link is shown. */
  downloadUrl?(connectionId: string, key: string): Promise<string>
  /** Catalogue sections beyond the main catalogue, such as layers from another service. */
  getExtraCatalogueSections?(): Promise<CatalogueSection[]>
}

const DataSourceContext = createContext<DataSource | null>(null)

export function DataSourceProvider({ dataSource, children }: { dataSource: DataSource; children?: ReactNode }) {
  return createElement(DataSourceContext.Provider, { value: dataSource }, children)
}

export function useDataSource(): DataSource {
  const dataSource = useContext(DataSourceContext)
  if (!dataSource) throw new Error('useDataSource must be used inside a DataSourceProvider.')
  return dataSource
}
