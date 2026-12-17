# @kartoza/map-explorer

Map Explorer as a React library: a catalogue page, a MapLibre map with a layer panel and legend, and the code that loads PMTiles, COG and COPC layers. It does not know where your data lives. You pass in a `DataSource` and the library reads everything through it.

## Install

```sh
npm install @kartoza/map-explorer
```

These are peer dependencies, so your app installs them: `react`, `react-dom`, `@chakra-ui/react`, `@emotion/react`, `@emotion/styled`, `framer-motion`, `react-icons`, `maplibre-gl`, `maplibre-gl-lidar`, `pmtiles`, `geotiff` and `@geomatico/maplibre-cog-protocol`.

## Host requirements

- Wrap the app in a `ChakraProvider`. Map Explorer uses the `kartoza` color scheme for the Map and Catalogue tabs and `accent` for catalogue buttons, so your Chakra theme must define both color scales (50 to 900). Hosts without a theme of their own can use the exported `mapExplorerTheme` (Kartoza brand colors), or add `kartozaScale` and `accentScale` to theirs.
- Import the stylesheet once: `import '@kartoza/map-explorer/style.css'`. It includes the MapLibre and point cloud styles.
- Give it a full-viewport container. The view is `position: fixed` and fills the window.

## Usage

```tsx
import { ChakraProvider } from '@chakra-ui/react'
import { MapExplorer, type DataSource } from '@kartoza/map-explorer'
import '@kartoza/map-explorer/style.css'
import { mapExplorerTheme as theme } from '@kartoza/map-explorer' // or your own theme with `kartoza` and `accent` scales

const dataSource: DataSource = {
  listLayers: () => api.get('/layers'),
  getCatalogue: () => api.get('/catalogue'),
  listCollections: () => api.get('/collections'),
  getCollection: (id) => api.get(`/collections/${id}`),
  layerUrl: (connectionId, key) => `/files/${connectionId}/${key}`,
  thumbnailUrl: async (connectionId, key) => `/files/${connectionId}/${key}`,
  getStyle: async (connectionId, styleKey) => api.getOrNull(`/files/${connectionId}/${styleKey}`),
}

export function App() {
  return (
    <ChakraProvider theme={theme}>
      <MapExplorer dataSource={dataSource} emptyCatalogueMessage="Nothing published yet." />
    </ChakraProvider>
  )
}
```

`MapExplorer` props:

- `dataSource` (required): see below.
- `onClose`: when set, a close button appears in the top bar. Leave it out when Map Explorer is the whole page.
- `emptyCatalogueMessage`: text shown when the catalogue has no datasets. Defaults to "No datasets published yet."
- `noConnectionsMessage`: text shown on the map when the data source has no connections. Defaults to "No data connections are available yet."

## The DataSource contract

- `listLayers()`: every map-ready file the search box offers, as `{ hasConnections, entries }`. Each entry has a connection id and name, a bucket name, a key and a format (`pmtiles`, `cog` or `copc`). `hasConnections` is false when no data connection exists at all, which makes the map show an empty-state message.
- `getCatalogue()`: the catalogue page content, grouped by connection. Each connection holds layers and GeoPackage groups.
- `listCollections()`: one summary per GeoPackage, shown in the layer panel so a user can add all its layers at once.
- `getCollection(id)`: the layers inside one collection.
- `layerUrl(connectionId, key, options?)`: a URL that MapLibre, pmtiles and geotiff can read with HTTP range requests. When `options.worker` is true the URL is read from a Web Worker (point clouds). A Worker cannot send headers, so that URL must be absolute and carry any auth itself, for example in a query parameter.
- `thumbnailUrl(connectionId, key)`: a URL for a catalogue preview image. It goes into an `<img>` tag, so it cannot depend on a request header.
- `getStyle(connectionId, styleKey)`: a saved MapLibre style by key, or `null` when there is none. For a PMTiles file the key is `styleKeyForPmtiles(key)`, which is `styles/default.json` in the layer's folder.
- `editStyle?(connectionId, pmtilesKey, layerName)`: opens your style editor. When it is missing, the "Edit style" link is not shown.
- `downloadUrl?(connectionId, key)`: a URL the browser opens to download the file. When it is missing, no "Download" link is shown.
- `getExtraCatalogueSections?()`: extra catalogue sections after the main ones, such as layers from another service. When it is missing, there are none.

## Other exports

- `DataSourceProvider` and `useDataSource` for host code that needs the same data source in a child tree.
- `loadLayerOntoMap`, `applyPmtilesVectorStyle`, `removeRenderedLayers`, `isRenderedIdFor`, `layerNameFromKey`, `layerIdFor`, `legendItemsFromStyle`, `styleKeyForPmtiles` and `getPmtilesStyle` for hosts that draw a single layer in their own map (CloudBench's S3 preview does).
- URL state helpers (`isMapViewUrlParamSet`, `setMapViewUrlParam`, `clearMapViewUrlParam`, `setMapExplorerLayersUrlParam`, `getMapExplorerLayersUrlParam`) and the `MapExplorerLayerRef` type. Map Explorer keeps the active tab and layers in the page URL so a refresh or a shared link restores them.
- `createMemoryDataSource(options)` for tests. Pass `catalogue`, `layers`, `collections` or `styles` as plain data, or override any method.

## Development

From the repository root: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`.

`npm run dev` starts the playground at http://localhost:5180: Map Explorer from `src/` with an in-memory DataSource over synthetic sample layers. See [playground/README.md](playground/README.md).
