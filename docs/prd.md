# PRD: Map Explorer as a standalone product

Status: draft, 2026-12-17
Owner: zamuzakki
Roadmap: [kartoza/GeoHosting#1179](https://github.com/kartoza/GeoHosting/issues/1179). Follow-up: [kartoza/GeoHosting#1180](https://github.com/kartoza/GeoHosting/issues/1180) (SSO permissions layer).

## Problem

Map Explorer lives inside CloudBench (`kartoza-cloudbench/web/src/components/MapExplorer`, about 2,400 lines of React). Only signed-in CloudBench users can open it, and only for buckets they connected in CloudBench.

The roadmap wants clients to run their own public Map Explorer as a subscribed product. That needs Map Explorer to run without CloudBench. CloudBench must keep its private Map Explorer and lose nothing.

## Goal

One codebase, two ways to run it:

- **Standalone**: a Docker image anyone can deploy. An admin points it at one or more S3 buckets, and the map and catalogue are public.
- **Integrated**: CloudBench installs Map Explorer as an npm package and renders it in its own app, behind its own login, reading the user's own S3 connections. No separate pod.

## Out of scope

- Subscription and billing. How a client subscribes (QGIS Cloud Desktop style, CloudBench style, or a product instance) is not decided yet.
- SSO and per-user permissions on the public catalogue. That is kartoza/GeoHosting#1180, after kartoza/GeoHosting#1179.
- Editing styles in standalone mode. Maputnik editing stays a CloudBench feature.
- GeoServer layers in standalone mode. The catalogue page lists them only when CloudBench provides them.
- Uploading or converting data in standalone mode. Standalone reads what CloudBench (or anything else) already published to the bucket.

## How Map Explorer depends on CloudBench today

| Dependency | Where | What standalone needs instead |
|---|---|---|
| Layer listing | `GET /api/s3/catalogue`, `/s3/objects/<conn>` | Own catalogue endpoint reading the same Portolan catalog |
| Layer collections | `/s3/collections`, `/s3/collections/<id>` | Same, from the Portolan catalog |
| Layer files (PMTiles, COG, COPC) and style JSON | Same-origin proxy `/s3/proxy/<conn>/<key>` with range requests, so the bucket needs no CORS. COPC passes the token as `?token=` because its Web Worker cannot set headers | Own read-only proxy with range support |
| Thumbnails | `POST /s3/presigned/<conn>/<key>` (an `<img>` cannot send the token header) | Own presign endpoint |
| Style editing | Maputnik + `uploadToS3` | Not offered. Host callback, CloudBench only |
| GeoServer layers | `getConnections`, `getWorkspaces`, `getLayers` | Not offered. Host-supplied, CloudBench only |
| App shell | `App.tsx`, `uiStore.requestOpenMapExplorer`, `utils/mapViewUrl`, `utils/nodeUrl`, `config/basemap` | Map-related utils move into the package. Opening from the S3 tree stays in CloudBench |

Backend logic to port for standalone: the read-only parts of `apps/s3/layer_groups.py` and `apps/s3/portolan.py` (catalog walking, scanned fallback when a bucket has no catalog).

## Design

### Repository layout

```
map-explorer/
  packages/map-explorer/   React library, built with Vite library mode
  apps/standalone/
    frontend/              thin shell that renders the library
    backend/               Django + DRF
  docker/                  Dockerfile, docker-compose.yml (with MinIO for local use)
  docs/
```

npm workspaces for the JavaScript side. Same stack as CloudBench (React 18, Chakra UI 2, MapLibre 4, pmtiles, maplibre-cog-protocol, maplibre-gl-lidar) so CloudBench does not pull a second copy of anything.

### The DataSource interface

The library never calls `fetch` on a CloudBench URL. The host passes a `DataSource`:

```ts
interface DataSource {
  getCatalogue(): Promise<CatalogueConnection[]>
  getCollection(id: string): Promise<LayerCollectionDetail>
  getLayerUrl(connectionId: string, key: string): string            // proxy URL that serves range requests
  getThumbnailUrl(connectionId: string, key: string): Promise<string>
  getStyle(connectionId: string, styleKey: string): Promise<Style | null>
  // Optional. Present only in CloudBench.
  editStyle?(connectionId: string, pmtilesKey: string, layerName: string): Promise<void>
  getServiceLayers?(): Promise<ServiceLayer[]>                       // GeoServer etc.
}
```

When an optional method is missing, the UI hides the control that uses it. It never shows a button that does nothing.

CloudBench implements `CloudbenchDataSource` on top of its existing API. Standalone implements `HttpDataSource` against its own backend.

### Standalone backend

- Django + DRF, PostgreSQL. Same stack as CloudBench and GeoHosting, so kartoza/GeoHosting#1180 can add OIDC later through standard Django auth.
- `S3Connection` model: endpoint, region, bucket, access key, secret (encrypted at rest, same approach as CloudBench `apps/core/crypto.py`), `is_public` flag.
- Admins configure connections in Django admin. Signing in to admin is the only login in phase 1.
- Public API, anonymous, read-only, only for connections with `is_public=True`:
  - `GET /api/catalogue`
  - `GET /api/collections/<id>`
  - `GET /api/proxy/<conn>/<key>` with `Range` support, limited to map-ready files (`.pmtiles`, `_3857` COG, `.copc.laz`), `styles/*.json` and thumbnails
  - `POST /api/presigned/<conn>/<key>` for thumbnails
  - `GET /health`
- The response shapes match CloudBench's, so the library types stay the same.

### Distribution

- Library: on each tag, CI runs `npm pack` and attaches the tarball to a GitHub Release. CloudBench depends on the tarball URL. The repo is public, so CloudBench's Docker build needs no token.
- Standalone: CI builds one image and pushes it to `ghcr.io/kartoza/map-explorer`. The image serves the frontend and the backend.

## Tickets

| Issue | Ticket | Size (hours) |
|---|---|---|
| #2 | Set up monorepo and CI | 3 |
| #3 | Extract map components behind a DataSource interface | 8 |
| #4 | Release the package for CloudBench | 2 |
| #5 | Standalone backend: S3 connections configured in Django admin | 5 |
| #6 | Standalone public catalogue API | 5 |
| #7 | Standalone app shell and Docker image | 5 |
| #8 | CloudBench uses the map-explorer package | 5 |
| #9 | Docs and e2e tests for both modes | 3 |

Order: #2, then #3. After #3, two tracks run in parallel: #4 and #8 (CloudBench), and #5, #6, #7 (standalone). #9 closes both.

Deadline: 2026-12-23.

## Acceptance

- CloudBench Map Explorer works as before: catalogue page, PMTiles, COG and COPC layers, legend, layer search, shareable map URL, Maputnik style editing. Existing Map Explorer tests pass from the new package.
- `docker compose up` in `docker/` starts standalone Map Explorer with MinIO. After an admin adds a bucket in Django admin, an anonymous visitor sees its layers on the map.
- A connection with `is_public=False` shows up nowhere in the public API.
- Standalone hides style editing and GeoServer layers instead of showing dead controls.

## Risks

- **CloudBench regression.** Map Explorer is in production. Mitigation: #8 keeps the CloudBench-facing behaviour identical and runs CloudBench's existing Map Explorer tests against the package.
- **Shared state with CloudBench.** `uiStore` and URL params are shared with the rest of CloudBench. The library takes callbacks and the URL state it needs as props instead of importing the store.
- **Proxy load.** Every tile request passes through the standalone backend, as it does in CloudBench today. Fine for phase 1. If a public map gets heavy traffic, a CDN in front of the proxy or presigned URLs with bucket CORS are the options to weigh then.
- **Two copies of portolan reading logic.** Standalone ports the read-only half. Moving it into a shared Python package is a later decision.
