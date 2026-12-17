// What Map Explorer renders: vector/raster PMTiles, an EPSG:3857 COG, or a
// COPC point cloud (drawn by maplibre-gl-lidar).
export type LayerFormat = 'pmtiles' | 'cog' | 'copc'

export interface S3LayerCatalogEntry {
  connectionId: string
  connectionName: string
  bucketName: string
  key: string
  format: LayerFormat
}

export interface S3LayerCatalog {
  /** Whether any data connection is configured at all (independent of whether any hold layers). */
  hasConnections: boolean
  entries: S3LayerCatalogEntry[]
}

export interface LayerCollectionSummary {
  id: string
  connectionId: string
  bucket: string
  name: string
  sourceName: string
  itemCount: number
  createdAt: string
}

export interface LayerCollectionItem {
  name: string
  key: string
  format: LayerFormat
}

export interface LayerCollectionDetail extends LayerCollectionSummary {
  items: LayerCollectionItem[]
}

export interface CatalogueLayerEntry {
  kind: 'layer'
  name: string
  // The file Map Explorer renders: a PMTiles, or an EPSG:3857 COG.
  key: string
  format: LayerFormat
  folder: string
  thumbnailKey: string | null
  size: number | null
  updated: string | null
}

// A GeoPackage: its sub-catalog and the layers/tables published from it.
export interface CatalogueGroupEntry {
  kind: 'group'
  id: string
  name: string
  folder: string
  sourceName: string
  sourceKey: string | null
  itemCount: number
  thumbnailKey: string | null
  updated: string
  layers: CatalogueLayerEntry[]
}

export type CatalogueEntry = CatalogueLayerEntry | CatalogueGroupEntry

export interface CatalogueConnection {
  connectionId: string
  connectionName: string
  bucket: string
  // False when the bucket has no catalog and its map-ready files were scanned instead.
  fromCatalog: boolean
  entries: CatalogueEntry[]
}

// A layer "Open on map" shows in Map Explorer (a GeoPackage opens several).
export interface MapTarget {
  connectionId: string
  bucketName: string
  key: string
  format?: LayerFormat
  name?: string
}

// A layer's thumbnail.png in its bucket.
export interface ThumbnailTarget {
  connectionId: string
  key: string
}

export interface StyleTarget {
  connectionId: string
  key: string
  name: string
}

export interface CatalogueItem {
  id: string
  title: string
  badge?: string
  description?: string
  // Cards from a connection show a thumbnail slot; extra sections may have none.
  hasThumbnail?: boolean
  thumbnail?: ThumbnailTarget
  // A GeoPackage card previews several of its layers, side by side.
  thumbnails?: ThumbnailTarget[]
  // Every layer "Open on map" (or "Open all on map") replaces the map with.
  mapTargets?: MapTarget[]
  styleTarget?: StyleTarget
  onBrowse?: () => void
  downloadHref?: string
  downloadOnClick?: () => void
}

export interface CatalogueSection {
  id: string
  title: string
  items: CatalogueItem[]
}

export interface MapLayerState {
  id: string
  connectionId: string
  bucketName: string
  key: string
  name: string
  format: LayerFormat
  color: string
  opacity: number
  status: 'loading' | 'ready' | 'error'
  bounds?: [number, number, number, number]
  isVector?: boolean
  /** A COPC layer's id in the map's LidarControl. */
  pointCloudId?: string
  sourceLayer?: string
  hasCustomStyle?: boolean
  styleMode?: 'default' | 'custom'
  /** Legend entries derived from the saved custom style, when there is one. */
  customLegend?: LegendItem[]
}

export interface LegendItem {
  label: string
  color: string
  kind: 'fill' | 'line' | 'circle'
}

/** A layer discovered across any connected S3 bucket that can be searched for and added to the map. */
export interface LayerSearchOption {
  connectionId: string
  connectionName: string
  bucketName: string
  key: string
  name: string
  format: LayerFormat
}
