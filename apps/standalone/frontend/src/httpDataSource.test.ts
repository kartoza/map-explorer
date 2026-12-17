import { afterEach, describe, expect, it, vi } from 'vitest'
import { createHttpDataSource } from './httpDataSource'

const BASE = 'https://maps.example.org'
const CONN = '11111111-2222-3333-4444-555555555555'

function mockFetch(response: Partial<Response> & { json?: () => Promise<unknown> }) {
  const fn = vi.fn().mockResolvedValue({ ok: true, status: 200, ...response })
  vi.stubGlobal('fetch', fn)
  return fn
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createHttpDataSource', () => {
  it('builds absolute layer URLs and encodes each path segment', () => {
    const ds = createHttpDataSource(BASE)
    expect(ds.layerUrl(CONN, 'roads/roads.pmtiles')).toBe(`${BASE}/api/proxy/${CONN}/roads/roads.pmtiles`)
    expect(ds.layerUrl(CONN, 'my folder/a b#1.tif', { worker: true })).toBe(
      `${BASE}/api/proxy/${CONN}/my%20folder/a%20b%231.tif`
    )
  })

  it('does not double the slash when the base ends with one', () => {
    expect(createHttpDataSource(`${BASE}/`).layerUrl(CONN, 'a.tif')).toBe(`${BASE}/api/proxy/${CONN}/a.tif`)
  })

  it('reads list endpoints', async () => {
    const fetchMock = mockFetch({ json: async () => [] })
    const ds = createHttpDataSource(BASE)
    await ds.getCatalogue()
    await ds.listLayers()
    await ds.listCollections()
    await ds.getCollection('a b')
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
      `${BASE}/api/catalogue`,
      `${BASE}/api/layers`,
      `${BASE}/api/collections`,
      `${BASE}/api/collections/a%20b`,
    ])
  })

  it('POSTs for a thumbnail and returns the url', async () => {
    const fetchMock = mockFetch({ json: async () => ({ url: 'https://s3.example/thumb.png?sig=1' }) })
    const url = await createHttpDataSource(BASE).thumbnailUrl(CONN, 'thumbs/my map.png')
    expect(url).toBe('https://s3.example/thumb.png?sig=1')
    expect(fetchMock).toHaveBeenCalledWith(`${BASE}/api/presigned/${CONN}/thumbs/my%20map.png`, {
      method: 'POST',
    })
  })

  it('returns the style JSON, or null on 404 or bad JSON', async () => {
    const ds = createHttpDataSource(BASE)
    mockFetch({ json: async () => ({ version: 8 }) })
    expect(await ds.getStyle(CONN, 'styles/a.json')).toEqual({ version: 8 })
    mockFetch({ ok: false, status: 404 })
    expect(await ds.getStyle(CONN, 'styles/a.json')).toBeNull()
    mockFetch({
      json: async () => {
        throw new SyntaxError('bad json')
      },
    })
    expect(await ds.getStyle(CONN, 'styles/a.json')).toBeNull()
  })

  it('throws with the status when a list endpoint fails', async () => {
    mockFetch({ ok: false, status: 500 })
    const ds = createHttpDataSource(BASE)
    await expect(ds.getCatalogue()).rejects.toThrow('500')
    await expect(ds.listLayers()).rejects.toThrow('500')
    await expect(ds.listCollections()).rejects.toThrow('500')
    await expect(ds.getCollection('x')).rejects.toThrow('500')
  })
})
