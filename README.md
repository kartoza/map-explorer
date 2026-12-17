# Map Explorer

Map Explorer is a React map viewer for cloud-native geodata (PMTiles, COG, COPC) stored in S3 buckets. It started inside Kartoza CloudBench. This repository separates it so it can run two ways: as a standalone Docker image with a public map and catalogue, or as an npm package that CloudBench renders behind its own login. See [docs/prd.md](docs/prd.md) for the plan.

## Layout

- `packages/map-explorer`: the `@kartoza/map-explorer` library (Vite library build, ES module output, bundled CSS at `style.css`). Map Explorer itself; data comes from a `DataSource` the host passes in. See [its README](packages/map-explorer/README.md).
- `apps/standalone/frontend`: the standalone web app. It renders the library full page against the backend API. See [its README](apps/standalone/frontend/README.md).
- `apps/standalone/backend`: the standalone Django backend. It has the `S3Connection` model, the Django admin where connections are configured and tested, the public catalogue API, the S3 proxy and `/health`. It also serves the built frontend. See [its README](apps/standalone/backend/README.md).
- `docker`: the Dockerfile, entrypoint and a compose file for a local demo. See [docker/README.md](docker/README.md).
- `e2e`: Playwright tests for the standalone app. See [Tests](#end-to-end-tests).
- `docs/prd.md`: product requirements.
- [docs/deploy-standalone.md](docs/deploy-standalone.md): deploy the Docker image, add buckets, what the proxy serves.
- [docs/datasource.md](docs/datasource.md): use the package in your own app and implement a `DataSource`.

## Development

Requires Node 22 or newer (`nvm use` reads `.nvmrc`).

```sh
npm install
npm run lint
npm run typecheck
npm test
npm run build
```

Each script runs in every workspace that defines it, in the order the workspaces are listed, so the library builds before the frontend. The library output is in `packages/map-explorer/dist` and the frontend output is in `apps/standalone/frontend/dist`.

## End-to-end tests

`e2e` holds Playwright tests for the standalone app. They need the compose stack from `docker/docker-compose.yml` running with its defaults, because they add the `sample-bucket` connection in the admin and check that a PMTiles layer loads.

```sh
docker compose -f docker/docker-compose.yml up -d --build --wait
npx playwright install --with-deps chromium
npm run e2e -w e2e
```

The first test expects no public connection yet, so run against a fresh stack (`docker compose -f docker/docker-compose.yml down -v` first). Settings, all optional: `E2E_BASE_URL` (default `http://localhost:8000`), `E2E_ADMIN_USER` (`admin`), `E2E_ADMIN_PASSWORD` (`local-only-admin-password`), `E2E_S3_ENDPOINT`, `E2E_S3_BUCKET`, `E2E_S3_ACCESS_KEY`, `E2E_S3_SECRET_KEY` (the compose MinIO values), and `E2E_CHROMIUM_PATH` to use a Chromium you already have instead of the one Playwright installs.

## CI

`.github/workflows/ci.yml` runs three jobs on pull requests and on pushes to `main`. `check` runs `npm ci`, lint, typecheck, test and build. `backend` runs ruff, black, a migrations check and pytest in `apps/standalone/backend`. `e2e-standalone` builds and starts the compose stack, then runs the Playwright tests. On failure it uploads the Playwright report and traces and prints the service logs.

`.github/workflows/docker.yml` builds the image on pull requests. On pushes to `main` and on `v*` tags it also pushes it to `ghcr.io/kartoza/map-explorer`.

## Releasing the package

1. Set `version` in `packages/map-explorer/package.json` and add its entry to `packages/map-explorer/CHANGELOG.md`.
2. Merge to `main`, then tag that commit `v<version>` and push the tag.
3. `.github/workflows/release.yml` checks the tag matches the version, runs the tests, builds, and attaches `kartoza-map-explorer-<version>.tgz` to a GitHub release. A tag with a hyphen (`v0.2.0-rc.1`) becomes a pre-release.

Hosts install the release tarball by URL. The repository is public, so no token is needed:

```sh
npm install https://github.com/kartoza/map-explorer/releases/download/v0.1.0/kartoza-map-explorer-0.1.0.tgz
```

## License

MIT. See [LICENSE](LICENSE).
