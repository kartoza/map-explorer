import type { DataSource } from './dataSource'

// Every converted layer lives in its own folder alongside a styles/ folder
// holding its default MapLibre style: the pmtiles file's parent directory is
// that layer folder.
export function styleKeyForPmtiles(pmtilesKey: string): string {
  const lastSlash = pmtilesKey.lastIndexOf('/')
  const folder = lastSlash >= 0 ? pmtilesKey.slice(0, lastSlash) : ''
  return folder ? `${folder}/styles/default.json` : 'styles/default.json'
}

/** A layer's saved default style, if one exists. */
export function getPmtilesStyle(
  dataSource: DataSource,
  connectionId: string,
  pmtilesKey: string
): Promise<Record<string, unknown> | null> {
  return dataSource.getStyle(connectionId, styleKeyForPmtiles(pmtilesKey))
}
