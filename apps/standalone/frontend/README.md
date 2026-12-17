# Standalone frontend

A thin Vite app that renders `MapExplorer` from `@kartoza/map-explorer` full page. It reads the catalogue from the standalone backend through `createHttpDataSource` in `src/httpDataSource.ts`.

The app is a read-only public map. It does not pass `editStyle`, `downloadUrl` or `getExtraCatalogueSections`, so the library hides those controls.

## How the data source maps to the API

| DataSource method | Request |
| --- | --- |
| `listLayers` | `GET /api/layers` |
| `getCatalogue` | `GET /api/catalogue` |
| `listCollections` | `GET /api/collections` |
| `getCollection(id)` | `GET /api/collections/<id>` |
| `layerUrl` | Absolute URL `<origin>/api/proxy/<connection>/<key>`. It is absolute so the COPC Web Worker can use it too. |
| `thumbnailUrl` | `POST /api/presigned/<connection>/<key>`, returns the `url` field. |
| `getStyle` | `GET` on the proxy URL of the style key. Returns `null` on a non-OK response or bad JSON. |

List endpoints throw an `Error` with the status code when the response is not OK.

## Run locally

Start the backend on port 8000 (see the [backend README](../backend/README.md)), then:

```sh
npm install            # at the repository root
npm run build --workspace @kartoza/map-explorer
npm run dev --workspace @kartoza/map-explorer-standalone
```

The dev server proxies `/api` and `/health` to `http://localhost:8000`. The library must be built once first, because the app imports its `dist`.

## Scripts

`lint`, `typecheck`, `test` and `build` work as in the library. The build output goes to `dist/`, which the Docker image copies into the backend image.
