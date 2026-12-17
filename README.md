# Map Explorer

Map Explorer is a React map viewer for cloud-native geodata (PMTiles, COG, COPC) stored in S3 buckets. It started inside Kartoza CloudBench. This repository separates it so it can run two ways: as a standalone Docker image with a public map and catalogue, or as an npm package that CloudBench renders behind its own login. See [docs/prd.md](docs/prd.md) for the plan.

## Layout

- `packages/map-explorer`: the `@kartoza/map-explorer` library (Vite library build, ES module output, bundled CSS at `style.css`). Map Explorer itself; data comes from a `DataSource` the host passes in. See [its README](packages/map-explorer/README.md).
- `apps/standalone/frontend`: the standalone web app. It renders the library full page against the backend API. See [its README](apps/standalone/frontend/README.md).
- `apps/standalone/backend`: the standalone Django backend. It has the `S3Connection` model, the Django admin where connections are configured and tested, the public catalogue API, the S3 proxy and `/health`. It also serves the built frontend. See [its README](apps/standalone/backend/README.md).
- `docker`: the Dockerfile, entrypoint and a compose file for a local demo. See [docker/README.md](docker/README.md).
- `docs/prd.md`: product requirements.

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

## CI

`.github/workflows/ci.yml` runs two jobs on pull requests and on pushes to `main`. `check` runs `npm ci`, lint, typecheck, test and build. `backend` runs ruff, black, a migrations check and pytest in `apps/standalone/backend`.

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
