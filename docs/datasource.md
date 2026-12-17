# Use Map Explorer in your own app

`@kartoza/map-explorer` is a React component. It does not know where your data lives. Your app passes in a `DataSource`, an object with a few functions, and the component reads everything through it. The standalone app does this with [`httpDataSource.ts`](../apps/standalone/frontend/src/httpDataSource.ts), which is a good working example.

## Install

The package is published as a tarball on each GitHub release. Install it by URL. The repository is public, so no token is needed.

```sh
npm install https://github.com/kartoza/map-explorer/releases/download/v0.1.0/kartoza-map-explorer-0.1.0.tgz
```

The URL has the form `https://github.com/kartoza/map-explorer/releases/download/vX/kartoza-map-explorer-X.tgz`, where `X` is the version in [the changelog](../packages/map-explorer/CHANGELOG.md).

## Peer dependencies

Your app installs these. The ranges are the ones in the package's `package.json`.

| Package | Range |
| --- | --- |
| `react`, `react-dom` | `^18.2.0` |
| `@chakra-ui/react` | `^2.8.2` |
| `@emotion/react` | `^11.11.3` |
| `@emotion/styled` | `^11.11.0` |
| `framer-motion` | `^10.18.0` |
| `react-icons` | `^5.0.1` |
| `maplibre-gl` | `^4.0.0` |
| `maplibre-gl-lidar` | `^0.11.1` |
| `pmtiles` | `^4.5.0` |
| `geotiff` | `^3.0.3` |
| `@geomatico/maplibre-cog-protocol` | `^0.9.3` |

## Host requirements

### Theme

Wrap the app in a Chakra `ChakraProvider`. Map Explorer uses two color schemes, so your theme must define both as scales from 50 to 900:

- `kartoza`: the Map and Catalogue tab buttons.
- `accent`: the catalogue buttons.

If you have no theme of your own, pass the exported `mapExplorerTheme`, which carries the Kartoza brand colors. If you have one, add the exported `kartozaScale` and `accentScale` to its `colors`, or define your own scales under those names.

### Stylesheet

Import the stylesheet once, anywhere that runs before the component renders. It includes the MapLibre and point cloud styles.

```ts
import '@kartoza/map-explorer/style.css'
```

The package exposes it as the `./style.css` export, which points at `dist/style.css`.

### Layout

The view is `position: fixed` and fills the window. Mount it where a full-page view makes sense.

## Minimal example

```tsx
import { ChakraProvider } from '@chakra-ui/react'
import { MapExplorer, mapExplorerTheme, type DataSource } from '@kartoza/map-explorer'
import '@kartoza/map-explorer/style.css'

const getJson = async (path: string) => {
  const response = await fetch(path)
  if (!response.ok) throw new Error(`GET ${path} failed with status ${response.status}`)
  return response.json()
}

const fileUrl = (connectionId: string, key: string) => `/api/proxy/${connectionId}/${key}`

const dataSource: DataSource = {
  listLayers: () => getJson('/api/layers'),
  getCatalogue: () => getJson('/api/catalogue'),
  listCollections: () => getJson('/api/collections'),
  getCollection: (id) => getJson(`/api/collections/${encodeURIComponent(id)}`),
  layerUrl: fileUrl,
  thumbnailUrl: async (connectionId, key) => fileUrl(connectionId, key),
  getStyle: async (connectionId, styleKey) => {
    const response = await fetch(fileUrl(connectionId, styleKey))
    return response.ok ? response.json() : null
  },
}

export function App() {
  return (
    <ChakraProvider theme={mapExplorerTheme}>
      <MapExplorer dataSource={dataSource} />
    </ChakraProvider>
  )
}
```

`layerUrl` must return something MapLibre can fetch. A relative path works only if the page is served from the same origin. The standalone app builds absolute URLs from `window.location.origin` and percent-encodes each key segment, which you should do for keys with spaces or special characters.

## MapExplorer props

| Prop | Required | What it does |
| --- | --- | --- |
| `dataSource` | Yes | The `DataSource` described below. |
| `onClose` | No | When set, a close button appears in the top bar. Leave it out when Map Explorer is the whole page. |
| `emptyCatalogueMessage` | No | Text on the catalogue tab when there are no datasets. Default: "No datasets published yet." |
| `noConnectionsMessage` | No | Text on the map when `listLayers()` reports `hasConnections: false`. Default: "No data connections are available yet." |

The active tab and the layers on the map are kept in the page URL (`?tab=catalogue` for the catalogue, no `tab` for the map), so a refresh or a shared link restores them.

## The DataSource contract

The types are in [`src/types.ts`](../packages/map-explorer/src/types.ts) and the interface is in [`src/dataSource.ts`](../packages/map-explorer/src/dataSource.ts). A connection id is whatever string identifies a bucket in your system. A key is the object path inside that bucket.

### Required methods

| Method | Returns | Contract |
| --- | --- | --- |
| `listLayers()` | `Promise<S3LayerCatalog>` | Every map-ready file the layer search box offers: `{ hasConnections, entries }`. Each entry has `connectionId`, `connectionName`, `bucketName`, `key` and `format` (`pmtiles`, `cog` or `copc`). `hasConnections` is true when any data connection exists, even an empty one. When it is false, the map shows the `noConnectionsMessage` text. |
| `getCatalogue()` | `Promise<CatalogueConnection[]>` | The catalogue tab content, grouped by connection. Each connection has `connectionId`, `connectionName`, `bucket`, `fromCatalog` and `entries`. An entry is a layer (`kind: 'layer'`) or a GeoPackage group (`kind: 'group'`) that holds its own layers. If the promise rejects, the catalogue shows as empty. |
| `listCollections()` | `Promise<LayerCollectionSummary[]>` | One summary per GeoPackage. The layer panel lists them under "Add from collection" so a user can add all of a collection's layers at once. |
| `getCollection(id)` | `Promise<LayerCollectionDetail>` | One collection with its `items` (`name`, `key`, `format`). Reject for an unknown id. |
| `layerUrl(connectionId, key, options?)` | `string` | A URL that MapLibre, `pmtiles` and `geotiff` read with HTTP range requests, so the server must support `Range`. When `options.worker` is true, the URL is fetched from a Web Worker (point clouds). A Worker cannot send headers, so that URL must be absolute and carry any auth itself, for example in a query parameter. |
| `thumbnailUrl(connectionId, key)` | `Promise<string>` | A URL for a catalogue preview image. It goes into an `<img>` tag, so it cannot rely on a request header. |
| `getStyle(connectionId, styleKey)` | `Promise<Record<string, unknown> \| null>` | A saved MapLibre style by its own key, or `null` when there is none. For a PMTiles file the key is `styleKeyForPmtiles(key)`, which is `styles/default.json` in the layer's folder. |

### Optional methods

When an optional method is missing, the matching control is not shown.

| Method | Control it enables |
| --- | --- |
| `editStyle?(connectionId, pmtilesKey, layerName)` | The "Edit style" link on catalogue cards. Your function opens your own style editor and returns a promise. |
| `downloadUrl?(connectionId, key)` | The "Download" link on catalogue cards. Return a URL the browser can open to download the file. A card without a source file shows a disabled "Download" when this method exists. |
| `getExtraCatalogueSections?()` | Extra catalogue sections after the main ones, for example layers from another service. Return `CatalogueSection[]`. If the promise rejects, the extra sections are skipped. |

The standalone app implements none of the optional methods.

## Helpers you may need

- `DataSourceProvider` and `useDataSource` give host code in a child tree the same data source.
- `loadLayerOntoMap`, `applyPmtilesVectorStyle`, `removeRenderedLayers`, `isRenderedIdFor`, `layerNameFromKey`, `layerIdFor`, `legendItemsFromStyle`, `styleKeyForPmtiles` and `getPmtilesStyle` let a host draw a single layer on its own map.
- `isMapViewUrlParamSet`, `setMapViewUrlParam`, `clearMapViewUrlParam`, `setMapExplorerLayersUrlParam`, `getMapExplorerLayersUrlParam`, `setMapExplorerTabUrlParam` and `getMapExplorerTabUrlParam` read and write the URL state.

## Test with an in-memory data source

`createMemoryDataSource(options)` returns a `DataSource` that needs no server. Pass `catalogue`, `layers`, `collections` or `styles` as plain data, or override any method. Optional methods stay absent unless you pass them, so you can test the controls that depend on them. Without `layers`, it builds the layer list from the catalogue. `layerUrl` and `thumbnailUrl` return `/memory/<connection id>/<key>` paths. The package's own tests and its playground use it.
