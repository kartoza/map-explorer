import type { DataSource } from '@kartoza/map-explorer'

const encodeKey = (key: string) => key.split('/').map(encodeURIComponent).join('/')

/** DataSource backed by the standalone Django API. The API is public, so no auth is sent. */
export function createHttpDataSource(baseUrl: string = window.location.origin): DataSource {
  const base = baseUrl.replace(/\/+$/, '')
  const proxyUrl = (connectionId: string, key: string) =>
    `${base}/api/proxy/${connectionId}/${encodeKey(key)}`

  async function getJson<T>(path: string): Promise<T> {
    const response = await fetch(`${base}${path}`)
    if (!response.ok) throw new Error(`GET ${path} failed with status ${response.status}`)
    return (await response.json()) as T
  }

  return {
    listLayers: () => getJson('/api/layers'),
    getCatalogue: () => getJson('/api/catalogue'),
    listCollections: () => getJson('/api/collections'),
    getCollection: (id) => getJson(`/api/collections/${encodeURIComponent(id)}`),
    layerUrl: proxyUrl,
    async thumbnailUrl(connectionId, key) {
      const path = `/api/presigned/${connectionId}/${encodeKey(key)}`
      const response = await fetch(`${base}${path}`, { method: 'POST' })
      if (!response.ok) throw new Error(`POST ${path} failed with status ${response.status}`)
      const body = (await response.json()) as { url: string }
      return body.url
    },
    async getStyle(connectionId, styleKey) {
      try {
        const response = await fetch(proxyUrl(connectionId, styleKey))
        if (!response.ok) return null
        return (await response.json()) as Record<string, unknown>
      } catch {
        return null
      }
    },
  }
}
